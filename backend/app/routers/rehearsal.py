"""Rehearsal mode endpoints (Module D).

Streaming endpoints emit SSE events consumed via fetch() streaming:
  event: session          {"session_id": ..., "question_bank": [...]}
  event: evaluation       AnswerEvaluation JSON (frontend may hide it)
  event: token            {"text": "..."}
  event: message_complete {"content": ..., "seed_id": ..., "covered_seed_ids": [...], "closed": bool}
  event: error            {"detail": "..."}
"""

import asyncio
import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from ..config import get_settings
from ..database import SessionLocal, get_db
from ..models import Case, CaseSummary, PrepPackage, RehearsalSession
from ..schemas import (
    AnswerEvaluation,
    CaseSummaryData,
    CounterReport,
    QuestionSeed,
    RehearsalAnswerIn,
    RehearsalReport,
    RehearsalSessionOut,
    TranscriptMessage,
)
from ..services import rehearsal_service
from ..services.demo_service import load_demo_fixture
from .cases import get_case_or_404

logger = logging.getLogger(__name__)

router = APIRouter(tags=["rehearsal"])

DEMO_TOKEN_DELAY_SECONDS = 0.025


# ---------------- session state helpers ----------------

def load_state(session: RehearsalSession) -> dict:
    state = session.transcript_json or {}
    return {
        "messages": [TranscriptMessage.model_validate(m) for m in state.get("messages", [])],
        "question_bank": [QuestionSeed.model_validate(s) for s in state.get("question_bank", [])],
        "current_seed_id": state.get("current_seed_id"),
        "closed": state.get("closed", False),
    }


def dump_state(messages, question_bank, current_seed_id, closed) -> dict:
    return {
        "messages": [m.model_dump() for m in messages],
        "question_bank": [s.model_dump() for s in question_bank],
        "current_seed_id": current_seed_id,
        "closed": closed,
    }


def covered_ids(bank: list[QuestionSeed]) -> list[int]:
    return [seed.id for seed in bank if seed.covered]


def _event(name: str, data) -> dict:
    return {"event": name, "data": json.dumps(data, ensure_ascii=False)}


async def _get_session_or_404(session_id: int, db) -> RehearsalSession:
    session = await db.get(RehearsalSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Prova oturumu bulunamadı.")
    return session


async def _load_case_context(db, case_id: int):
    """Returns (case, summary, counter_report) or raises."""
    case = await db.get(Case, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Dava dosyası bulunamadı.")
    result = await db.execute(
        select(PrepPackage)
        .where(PrepPackage.case_id == case_id)
        .order_by(PrepPackage.created_at.desc(), PrepPackage.id.desc())
    )
    package = result.scalars().first()
    if package is None or not package.counter_arguments_json:
        raise HTTPException(
            status_code=400,
            detail="Prova için önce hazırlık paketi (karşı argüman raporu) oluşturulmalıdır.",
        )
    result = await db.execute(select(CaseSummary).where(CaseSummary.case_id == case_id))
    stored_summary = result.scalar_one_or_none()
    if stored_summary is None:
        raise HTTPException(status_code=400, detail="Dava özeti bulunamadı.")
    return (
        case,
        CaseSummaryData.model_validate(stored_summary.summary_json),
        CounterReport.model_validate(package.counter_arguments_json),
    )


# ---------------- start session ----------------

@router.post("/api/cases/{case_id}/rehearsal")
async def start_rehearsal(case_id: int):
    return EventSourceResponse(_start_events(case_id))


async def _start_events(case_id: int):
    async with SessionLocal() as db:
        try:
            case, summary, counter = await _load_case_context(db, case_id)
        except HTTPException as error:
            yield _event("error", {"detail": error.detail})
            return

        bank = rehearsal_service.build_question_bank(counter)
        if not bank:
            yield _event("error", {"detail": "Karşı argüman raporu boş; prova başlatılamıyor."})
            return

        session = RehearsalSession(case_id=case_id)
        db.add(session)
        await db.commit()
        await db.refresh(session)

        yield _event(
            "session",
            {
                "session_id": session.id,
                "question_bank": [s.model_dump() for s in bank],
            },
        )

        opening_seed = bank[0]
        try:
            if get_settings().demo_mode:
                script = load_demo_fixture("rehearsal_script") or {}
                content = script.get(
                    "opening", "Sayın meslektaşım, iddialarınız dayanaktan yoksundur."
                )
                async for token_event in _stream_demo_text(content):
                    yield token_event
            else:
                system_prompt = rehearsal_service.build_system_prompt(
                    case.represented_party, summary, counter
                )
                chunks: list[str] = []
                async for chunk in rehearsal_service.stream_ai_turn(
                    system_prompt, [], rehearsal_service.opening_director_note(opening_seed)
                ):
                    chunks.append(chunk)
                    yield _event("token", {"text": chunk})
                content = "".join(chunks)
        except Exception as error:  # noqa: BLE001
            logger.exception("Rehearsal opening failed")
            yield _event("error", {"detail": f"Prova başlatılamadı: {error}"})
            return

        messages = [TranscriptMessage(role="ai", content=content, seed_id=opening_seed.id)]
        session.transcript_json = dump_state(messages, bank, opening_seed.id, False)
        await db.commit()
        yield _event(
            "message_complete",
            {
                "content": content,
                "seed_id": opening_seed.id,
                "covered_seed_ids": covered_ids(bank),
                "closed": False,
            },
        )


# ---------------- submit answer ----------------

@router.post("/api/rehearsal/{session_id}/answer")
async def submit_answer(session_id: int, payload: RehearsalAnswerIn):
    return EventSourceResponse(_answer_events(session_id, payload.answer))


async def _answer_events(session_id: int, answer: str):
    async with SessionLocal() as db:
        session = await db.get(RehearsalSession, session_id)
        if session is None:
            yield _event("error", {"detail": "Prova oturumu bulunamadı."})
            return
        if session.ended_at is not None:
            yield _event("error", {"detail": "Bu prova oturumu sona erdi."})
            return

        state = load_state(session)
        messages: list[TranscriptMessage] = state["messages"]
        bank: list[QuestionSeed] = state["question_bank"]
        if state["closed"]:
            yield _event("error", {"detail": "Soru bankası tükendi; provayı bitirebilirsiniz."})
            return

        try:
            case, summary, counter = await _load_case_context(db, session.case_id)
        except HTTPException as error:
            yield _event("error", {"detail": error.detail})
            return

        current_seed = next(
            (s for s in bank if s.id == state["current_seed_id"]), None
        )
        last_challenge = next(
            (m.content for m in reversed(messages) if m.role == "ai"), ""
        )

        try:
            if get_settings().demo_mode:
                async for event in _demo_answer_flow(
                    db, session, messages, bank, current_seed, answer
                ):
                    yield event
                return

            # 1) evaluate the answer (with on-demand passage retrieval)
            passages = await rehearsal_service.retrieve_answer_passages(
                session.case_id, answer
            )
            evaluation = await rehearsal_service.evaluate_answer(
                case.represented_party, last_challenge, current_seed, answer, passages
            )
            yield _event("evaluation", evaluation.model_dump())

            messages.append(
                TranscriptMessage(
                    role="user",
                    content=answer,
                    seed_id=current_seed.id if current_seed else None,
                    evaluation=evaluation,
                )
            )

            # 2) decide: press, pivot or close
            move, next_seed = rehearsal_service.decide_next_move(
                current_seed, evaluation, bank
            )
            if move == "press":
                note = rehearsal_service.press_director_note(next_seed)
            elif move == "pivot":
                note = rehearsal_service.pivot_director_note(next_seed)
            else:
                note = rehearsal_service.closing_director_note()
            closed = move == "close"

            # 3) stream the opposing counsel's reply
            system_prompt = rehearsal_service.build_system_prompt(
                case.represented_party, summary, counter
            )
            chunks: list[str] = []
            async for chunk in rehearsal_service.stream_ai_turn(
                system_prompt, messages, note
            ):
                chunks.append(chunk)
                yield _event("token", {"text": chunk})
            content = "".join(chunks)
        except Exception as error:  # noqa: BLE001
            logger.exception("Rehearsal answer flow failed")
            yield _event("error", {"detail": f"Yanıt işlenemedi: {error}"})
            return

        seed_id = next_seed.id if next_seed else None
        messages.append(TranscriptMessage(role="ai", content=content, seed_id=seed_id))
        session.transcript_json = dump_state(messages, bank, seed_id, closed)
        await db.commit()
        yield _event(
            "message_complete",
            {
                "content": content,
                "seed_id": seed_id,
                "covered_seed_ids": covered_ids(bank),
                "closed": closed,
            },
        )


async def _demo_answer_flow(db, session, messages, bank, current_seed, answer):
    """Replay the scripted demo exchange regardless of the user's input."""
    script = load_demo_fixture("rehearsal_script") or {}
    turns = script.get("turns", [])
    turn_index = sum(1 for m in messages if m.role == "user")
    if turn_index >= len(turns):
        yield _event("error", {"detail": "Demo senaryosu tamamlandı; provayı bitirin."})
        return
    turn = turns[turn_index]

    evaluation = rehearsal_service.normalize_evaluation(turn.get("evaluation") or {})
    yield _event("evaluation", evaluation.model_dump())
    messages.append(
        TranscriptMessage(
            role="user",
            content=answer,
            seed_id=current_seed.id if current_seed else None,
            evaluation=evaluation,
        )
    )

    if current_seed is not None:
        current_seed.covered = True
    content = turn.get("reply", "")
    async for token_event in _stream_demo_text(content):
        yield token_event

    closed = turn_index + 1 >= len(turns)
    next_seed_id = turn.get("seed_id")
    messages.append(TranscriptMessage(role="ai", content=content, seed_id=next_seed_id))
    session.transcript_json = dump_state(messages, bank, next_seed_id, closed)
    await db.commit()
    yield _event(
        "message_complete",
        {
            "content": content,
            "seed_id": next_seed_id,
            "covered_seed_ids": covered_ids(bank),
            "closed": closed,
        },
    )


async def _stream_demo_text(content: str):
    """Simulate token streaming for demo mode."""
    for word in content.split(" "):
        yield _event("token", {"text": word + " "})
        await asyncio.sleep(DEMO_TOKEN_DELAY_SECONDS)


# ---------------- end session & report ----------------

@router.post("/api/rehearsal/{session_id}/end", response_model=RehearsalReport)
async def end_rehearsal(session_id: int, db: AsyncSession = Depends(get_db)):
    session = await _get_session_or_404(session_id, db)
    if session.evaluation_json:
        return RehearsalReport.model_validate(session.evaluation_json)

    state = load_state(session)
    if not state["messages"]:
        raise HTTPException(status_code=400, detail="Prova hiç başlamadı.")

    case = await db.get(Case, session.case_id)
    if get_settings().demo_mode:
        script = load_demo_fixture("rehearsal_script") or {}
        report = rehearsal_service.normalize_report(
            script.get("report") or {}, state["question_bank"]
        )
    else:
        report = await rehearsal_service.generate_report(
            case.represented_party if case else "davaci",
            state["question_bank"],
            state["messages"],
        )

    session.ended_at = datetime.now(timezone.utc)
    session.evaluation_json = report.model_dump()
    await db.commit()
    return report


@router.get("/api/rehearsal/{session_id}/report", response_model=RehearsalReport)
async def get_rehearsal_report(session_id: int, db: AsyncSession = Depends(get_db)):
    session = await _get_session_or_404(session_id, db)
    if not session.evaluation_json:
        raise HTTPException(
            status_code=404, detail="Rapor henüz oluşturulmadı; önce provayı bitirin."
        )
    return RehearsalReport.model_validate(session.evaluation_json)


@router.get("/api/rehearsal/{session_id}/report/pdf")
async def download_rehearsal_report_pdf(session_id: int, db: AsyncSession = Depends(get_db)):
    from fastapi.responses import FileResponse

    from ..services.pdf_export import build_rehearsal_report_pdf

    session = await _get_session_or_404(session_id, db)
    if not session.evaluation_json:
        raise HTTPException(
            status_code=404, detail="Rapor henüz oluşturulmadı; önce provayı bitirin."
        )
    case = await db.get(Case, session.case_id)
    path = await asyncio.to_thread(
        build_rehearsal_report_pdf, session, session.evaluation_json, case
    )
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=f"alaw_prova_raporu_{session_id}.pdf",
    )


@router.get("/api/rehearsal/{session_id}", response_model=RehearsalSessionOut)
async def get_rehearsal_session(session_id: int, db: AsyncSession = Depends(get_db)):
    session = await _get_session_or_404(session_id, db)
    state = load_state(session)
    return RehearsalSessionOut(
        id=session.id,
        case_id=session.case_id,
        started_at=session.started_at,
        ended_at=session.ended_at,
        messages=state["messages"],
        question_bank=state["question_bank"],
        has_report=bool(session.evaluation_json),
    )


@router.get("/api/cases/{case_id}/rehearsals", response_model=list[RehearsalSessionOut])
async def list_case_rehearsals(case_id: int, db: AsyncSession = Depends(get_db)):
    await get_case_or_404(case_id, db)
    result = await db.execute(
        select(RehearsalSession)
        .where(RehearsalSession.case_id == case_id)
        .order_by(RehearsalSession.started_at.desc())
    )
    sessions = result.scalars().all()
    output = []
    for session in sessions:
        state = load_state(session)
        output.append(
            RehearsalSessionOut(
                id=session.id,
                case_id=session.case_id,
                started_at=session.started_at,
                ended_at=session.ended_at,
                messages=state["messages"],
                question_bank=state["question_bank"],
                has_report=bool(session.evaluation_json),
            )
        )
    return output
