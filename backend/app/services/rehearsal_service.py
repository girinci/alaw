"""Rehearsal mode session engine (Module D).

The AI plays opposing counsel. Its question bank is built from the
counter-argument report: every counter-argument, procedural objection
and missing-evidence risk becomes a seed for one or more challenges.

Context management (Section 5): rehearsal calls receive the approved
case summary + the counter-argument report + the running transcript —
never raw documents. When the user's answer references concrete facts,
up to 5 relevant passages are retrieved on demand.

Session state lives in RehearsalSession.transcript_json:
{"messages": [TranscriptMessage...], "question_bank": [QuestionSeed...],
 "current_seed_id": int | None, "closed": bool}
"""

import asyncio
import json
import logging

from ..schemas import (
    AnswerEvaluation,
    ArticleRef,
    CaseSummaryData,
    CounterReport,
    QuestionSeed,
    RehearsalReport,
    TranscriptMessage,
)
from .llm_service import get_llm_service
from .prompt_loader import render_prompt
from .vector_store import get_vector_store

logger = logging.getLogger(__name__)

MAX_PRESSES_PER_SEED = 2
WEAK_ANSWER_THRESHOLD = 2  # strength <= threshold -> press the same point
ON_DEMAND_PASSAGES = 5
TRANSCRIPT_WINDOW = 16  # last N messages sent to the model

PARTY_LABELS = {"davaci": "davacı", "davali": "davalı", "unknown": "davacı"}


# ---------------- question bank ----------------

def build_question_bank(counter: CounterReport) -> list[QuestionSeed]:
    """Strongest counter-arguments first, then procedural objections,
    then missing-evidence risks."""
    seeds: list[QuestionSeed] = []
    next_id = 1
    for item in sorted(
        counter.counter_arguments, key=lambda c: c.strength_rating, reverse=True
    ):
        seeds.append(
            QuestionSeed(
                id=next_id,
                kind="counter_argument",
                text=item.argument,
                supporting_article=item.supporting_article,
                suggested_response=item.suggested_response,
            )
        )
        next_id += 1
    for objection in counter.procedural_objections:
        seeds.append(
            QuestionSeed(
                id=next_id,
                kind="procedural_objection",
                text=f"({objection.objection_type}) {objection.explanation}",
                supporting_article=objection.supporting_article,
            )
        )
        next_id += 1
    for risk in counter.missing_evidence_risks:
        seeds.append(
            QuestionSeed(
                id=next_id,
                kind="missing_evidence",
                text=f"{risk.risk} — {risk.explanation}",
            )
        )
        next_id += 1
    return seeds


def next_open_seed(bank: list[QuestionSeed]) -> QuestionSeed | None:
    return next((seed for seed in bank if not seed.covered), None)


def decide_next_move(
    seed: QuestionSeed | None, evaluation: AnswerEvaluation, bank: list[QuestionSeed]
) -> tuple[str, QuestionSeed | None]:
    """Returns ("press", same_seed) | ("pivot", next_seed) | ("close", None)."""
    if (
        seed is not None
        and evaluation.answer_strength <= WEAK_ANSWER_THRESHOLD
        and seed.presses < MAX_PRESSES_PER_SEED
    ):
        seed.presses += 1
        return "press", seed
    if seed is not None:
        seed.covered = True
    upcoming = next_open_seed(bank)
    if upcoming is not None:
        return "pivot", upcoming
    return "close", None


# ---------------- prompt assembly ----------------

def build_system_prompt(
    represented_party: str, summary: CaseSummaryData, counter: CounterReport
) -> str:
    return render_prompt(
        "rehearsal_system",
        represented_party=PARTY_LABELS.get(represented_party, "davacı"),
        summary_block=json.dumps(
            summary.model_dump(exclude={"validation_warnings"}), ensure_ascii=False
        ),
        counter_block=counter.model_dump_json(),
    )


def transcript_to_llm_messages(
    messages: list[TranscriptMessage], director_note: str
) -> list[dict]:
    """Map the transcript to alternating Claude messages. The director
    note steers the next AI turn without polluting the visible dialogue."""
    llm_messages: list[dict] = [
        {
            "role": "user",
            "content": "(Duruşma provası başladı. Karşı taraf vekili olarak sözü alın.)",
        }
    ]
    for message in messages[-TRANSCRIPT_WINDOW:]:
        role = "assistant" if message.role == "ai" else "user"
        if llm_messages and llm_messages[-1]["role"] == role:
            llm_messages[-1]["content"] += "\n\n" + message.content
        else:
            llm_messages.append({"role": role, "content": message.content})
    note = f"(YÖNETMEN NOTU — kullanıcıya gösterilmez: {director_note})"
    if llm_messages[-1]["role"] == "user":
        llm_messages[-1]["content"] += "\n\n" + note
    else:
        llm_messages.append({"role": "user", "content": note})
    return llm_messages


def opening_director_note(seed: QuestionSeed) -> str:
    return (
        "Oturumu aç: en güçlü karşı argümanınla doğrudan meydan oku. "
        f"Kullanacağın argüman (seed {seed.id}): {seed.text}"
    )


def press_director_note(seed: QuestionSeed) -> str:
    return (
        "Kullanıcının yanıtı zayıftı; aynı noktaya daha sert yüklen, "
        f"açığı somutlaştır. Konu (seed {seed.id}): {seed.text}"
    )


def pivot_director_note(seed: QuestionSeed) -> str:
    return (
        "Kullanıcının yanıtı yeterliydi; hiçbir şeyi açıkça kabul etmeden "
        f"yeni saldırı hattına geç (seed {seed.id}): {seed.text}"
    )


def closing_director_note() -> str:
    return (
        "Soru bankası tükendi. Kısa, sert bir kapanış beyanıyla oturumu bitir "
        "ve sözü mahkemeye bırak. Yeni soru sorma."
    )


# ---------------- LLM interactions ----------------

async def stream_ai_turn(
    system_prompt: str, messages: list[TranscriptMessage], director_note: str
):
    """Yield text chunks of the opposing counsel's next intervention."""
    llm_messages = transcript_to_llm_messages(messages, director_note)
    async for chunk in get_llm_service().stream(
        system=system_prompt, messages=llm_messages, max_tokens=1024
    ):
        yield chunk


async def retrieve_answer_passages(case_id: int, answer: str) -> list[dict]:
    try:
        return await asyncio.to_thread(
            get_vector_store().query_documents, case_id, answer, ON_DEMAND_PASSAGES
        )
    except Exception:  # noqa: BLE001 — retrieval is a nice-to-have here
        logger.warning("On-demand passage retrieval failed", exc_info=True)
        return []


async def evaluate_answer(
    represented_party: str,
    challenge: str,
    seed: QuestionSeed | None,
    answer: str,
    passages: list[dict],
) -> AnswerEvaluation:
    passages_block = "\n\n".join(
        f"[passage_id={p['metadata']['passage_id']}] ({p['metadata']['file_name']}, "
        f"sayfa {p['metadata']['page_number']})\n{p['text']}"
        for p in passages
    ) or "(pasaj alınmadı)"
    prompt = render_prompt(
        "rehearsal_evaluate",
        represented_party=PARTY_LABELS.get(represented_party, "davacı"),
        challenge_block=challenge or "(ilk soru)",
        seed_block=seed.model_dump_json() if seed else "{}",
        passages_block=passages_block,
        answer_block=answer,
    )
    raw = await get_llm_service().complete_json(
        system="You are a strict but constructive Turkish litigation coach. "
        "Return only valid JSON.",
        user=prompt,
        max_tokens=1500,
    )
    return normalize_evaluation(raw)


def normalize_evaluation(raw: dict) -> AnswerEvaluation:
    try:
        strength = min(5, max(1, int(raw.get("answer_strength") or 3)))
    except (TypeError, ValueError):
        strength = 3
    articles = []
    for item in raw.get("suggested_articles") or []:
        if isinstance(item, dict) and item.get("madde_no"):
            articles.append(
                ArticleRef(kanun=str(item.get("kanun") or ""), madde_no=str(item["madde_no"]))
            )
    return AnswerEvaluation(
        answer_strength=strength,
        missed_points=[str(p) for p in raw.get("missed_points") or [] if p],
        suggested_articles=articles,
        better_response_hint=str(raw.get("better_response_hint") or ""),
    )


async def generate_report(
    represented_party: str,
    bank: list[QuestionSeed],
    messages: list[TranscriptMessage],
) -> RehearsalReport:
    prompt = render_prompt(
        "rehearsal_report",
        represented_party=PARTY_LABELS.get(represented_party, "davacı"),
        bank_block=json.dumps([s.model_dump() for s in bank], ensure_ascii=False),
        transcript_block=json.dumps(
            [m.model_dump() for m in messages], ensure_ascii=False
        ),
    )
    raw = await get_llm_service().complete_json(
        system="You are a strict but constructive Turkish litigation coach. "
        "Return only valid JSON.",
        user=prompt,
        max_tokens=4096,
    )
    return normalize_report(raw, bank)


def normalize_report(raw: dict, bank: list[QuestionSeed]) -> RehearsalReport:
    """Lenient normalization so imperfect LLM output still validates."""
    if not isinstance(raw, dict):
        raw = {}
    try:
        score = min(5, max(1, int(raw.get("overall_score") or 3)))
    except (TypeError, ValueError):
        score = 3

    def highlight(node) -> dict | None:
        if not isinstance(node, dict):
            return None
        return {
            "question": str(node.get("question") or ""),
            "answer_excerpt": str(node.get("answer_excerpt") or ""),
            "comment": str(node.get("comment") or ""),
        }

    valid_seed_ids = {seed.id for seed in bank}
    performance = []
    for item in raw.get("counter_argument_performance") or []:
        if not isinstance(item, dict) or not item.get("argument"):
            continue
        handled = item.get("handled")
        if handled not in {"iyi", "orta", "zayif", "ele_alinmadi"}:
            handled = "orta"
        seed_id = item.get("seed_id")
        performance.append(
            {
                "seed_id": seed_id if seed_id in valid_seed_ids else None,
                "argument": str(item["argument"]),
                "handled": handled,
                "note": str(item.get("note") or ""),
            }
        )

    articles = []
    for item in raw.get("recommended_articles") or []:
        if isinstance(item, dict) and item.get("madde_no"):
            articles.append(
                {
                    "kanun": str(item.get("kanun") or ""),
                    "madde_no": str(item["madde_no"]),
                    "reason": str(item.get("reason") or ""),
                }
            )

    return RehearsalReport(
        overall_summary=str(raw.get("overall_summary") or ""),
        overall_score=score,
        strongest_answer=highlight(raw.get("strongest_answer")),
        weakest_answer=highlight(raw.get("weakest_answer")),
        counter_argument_performance=performance,
        recommended_articles=articles,
        recommendations=[str(r) for r in raw.get("recommendations") or [] if r],
    )
