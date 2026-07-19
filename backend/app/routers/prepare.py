"""Preparation pipeline endpoint with SSE progress streaming (Module C).

POST /api/cases/{id}/prepare streams:
  event: progress        {"step": 1, "total": 5, "label": "...", "status": "started"|"done"}
  event: stage_complete  {"stage": "memo"|"strengths_weaknesses"|"counter_arguments", "payload": {...}}
  event: done            {"package_id": ...}
  event: error           {"detail": "..."}

The frontend consumes this with fetch() streaming (EventSource cannot POST).
In DEMO_MODE the same event sequence is replayed from the prebuilt package
with short artificial delays, so the live-progress UI works without an
API key.
"""

import asyncio
import json
import logging

from fastapi import APIRouter
from sqlalchemy import delete, select
from sse_starlette.sse import EventSourceResponse

from ..config import get_settings
from ..database import SessionLocal
from ..models import Case, CaseSummary, PrepPackage
from ..schemas import CaseSummaryData
from ..services import pipeline_service
from ..services.demo_service import load_demo_package

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/cases", tags=["pipeline"])

PIPELINE_STEPS = [
    "Belgeler indeksleniyor",
    "Mevzuat taranıyor",
    "Analiz hazırlanıyor",
    "Karşı argümanlar değerlendiriliyor",
    "Paket derleniyor",
]

DEMO_STEP_DELAY_SECONDS = 0.9


def _event(name: str, data: dict) -> dict:
    return {"event": name, "data": json.dumps(data, ensure_ascii=False)}


def _progress(step: int, status: str) -> dict:
    return _event(
        "progress",
        {
            "step": step + 1,
            "total": len(PIPELINE_STEPS),
            "label": PIPELINE_STEPS[step],
            "status": status,
        },
    )


@router.post("/{case_id}/prepare")
async def prepare_case(case_id: int):
    return EventSourceResponse(_pipeline_events(case_id))


async def _pipeline_events(case_id: int):
    async with SessionLocal() as db:
        case = await db.get(Case, case_id)
        if case is None:
            yield _event("error", {"detail": "Dava dosyası bulunamadı."})
            return
        result = await db.execute(select(CaseSummary).where(CaseSummary.case_id == case_id))
        stored_summary = result.scalar_one_or_none()
        if stored_summary is None or not stored_summary.approved:
            yield _event(
                "error",
                {"detail": "Analiz başlamadan önce dava özeti onaylanmalıdır."},
            )
            return

        case.status = "analysis"
        await db.commit()

        try:
            if get_settings().demo_mode:
                async for event in _run_demo_pipeline(db, case):
                    yield event
            else:
                summary = CaseSummaryData.model_validate(stored_summary.summary_json)
                async for event in _run_real_pipeline(db, case, summary):
                    yield event
        except Exception as error:  # noqa: BLE001 — stream the failure to the UI
            logger.exception("Pipeline failed for case %d", case_id)
            await db.rollback()
            case = await db.get(Case, case_id)
            if case is not None:
                case.status = "summary_review"
                await db.commit()
            yield _event(
                "error",
                {"detail": f"Analiz sırasında hata oluştu: {error}"},
            )


async def _save_package(db, case, memo, strengths, counter, unverified) -> PrepPackage:
    # One package per case: a re-run replaces the previous package
    await db.execute(delete(PrepPackage).where(PrepPackage.case_id == case.id))
    package = PrepPackage(
        case_id=case.id,
        research_memo_json=memo,
        strengths_weaknesses_json=strengths,
        counter_arguments_json=counter,
        unverified_citations_json=unverified,
    )
    db.add(package)
    case.status = "completed"
    await db.commit()
    await db.refresh(package)
    return package


async def _run_real_pipeline(db, case, summary: CaseSummaryData):
    # Step 1: load/validate the case's passage index
    yield _progress(0, "started")
    valid_passage_ids = await pipeline_service.get_valid_passage_ids(db, case.id)
    if not valid_passage_ids:
        raise RuntimeError("Bu dosyada indekslenmiş pasaj yok.")
    yield _progress(0, "done")

    # Step 2: legislation retrieval (core set + widened set for stage 3)
    yield _progress(1, "started")
    core_articles, counter_articles = await pipeline_service.retrieve_pipeline_articles(summary)
    yield _progress(1, "done")

    # Step 3: research memo + strengths/weaknesses
    yield _progress(2, "started")
    memo, unverified_memo = await pipeline_service.run_memo_stage(
        summary, case.represented_party, case.id, core_articles, valid_passage_ids
    )
    yield _event("stage_complete", {"stage": "memo", "payload": memo.model_dump()})
    strengths, unverified_strengths = await pipeline_service.run_strengths_stage(
        summary, case.represented_party, case.id, memo, core_articles, valid_passage_ids
    )
    yield _event(
        "stage_complete",
        {"stage": "strengths_weaknesses", "payload": strengths.model_dump()},
    )
    yield _progress(2, "done")

    # Step 4: counter-argument report
    yield _progress(3, "started")
    counter, unverified_counter = await pipeline_service.run_counter_stage(
        summary, case.represented_party, case.id, strengths, counter_articles,
        valid_passage_ids,
    )
    yield _event(
        "stage_complete",
        {"stage": "counter_arguments", "payload": counter.model_dump()},
    )
    yield _progress(3, "done")

    # Step 5: assemble and store the package
    yield _progress(4, "started")
    unverified = [
        u.model_dump() for u in (*unverified_memo, *unverified_strengths, *unverified_counter)
    ]
    package = await _save_package(
        db, case, memo.model_dump(), strengths.model_dump(), counter.model_dump(), unverified
    )
    yield _progress(4, "done")
    yield _event("done", {"package_id": package.id})


async def _run_demo_pipeline(db, case):
    package_data = await load_demo_package(db, case)
    if package_data is None:
        raise RuntimeError(
            "Demo paketi bulunamadı (examples/demo_package/prep_package.json)."
        )
    stage_events = [
        ("memo", package_data["research_memo"]),
        ("strengths_weaknesses", package_data["strengths_weaknesses"]),
        ("counter_arguments", package_data["counter_arguments"]),
    ]
    for step in range(len(PIPELINE_STEPS)):
        yield _progress(step, "started")
        await asyncio.sleep(DEMO_STEP_DELAY_SECONDS)
        if step == 2:
            yield _event("stage_complete", {"stage": stage_events[0][0], "payload": stage_events[0][1]})
            yield _event("stage_complete", {"stage": stage_events[1][0], "payload": stage_events[1][1]})
        elif step == 3:
            yield _event("stage_complete", {"stage": stage_events[2][0], "payload": stage_events[2][1]})
        yield _progress(step, "done")

    package = await _save_package(
        db,
        case,
        package_data["research_memo"],
        package_data["strengths_weaknesses"],
        package_data["counter_arguments"],
        package_data.get("unverified_citations", []),
    )
    yield _event("done", {"package_id": package.id})
