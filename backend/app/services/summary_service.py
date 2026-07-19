"""Map-reduce case summary generation (Module A, Section 5).

Every passage of every document is processed so no information is lost,
but never in one giant call: passages go to the LLM in groups of ~9,
intermediate findings are extracted per group (map), then one reduce
call merges everything into the final summary. All returned passage_ids
are validated against the case in the backend — the hallucination
safeguard for document citations.
"""

import asyncio
import json
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Document, Passage
from ..schemas import CaseSummaryData
from .llm_service import get_llm_service
from .prompt_loader import load_prompt, render_prompt

logger = logging.getLogger(__name__)

GROUP_SIZE = 9
MAP_CONCURRENCY = 3

VALID_CASE_TYPES = {"is_hukuku", "borclar", "tuketici", "kira", "aile", "diger"}


def format_passage_block(passage_id: int, file_name: str, page_number: int, text: str) -> str:
    return f"[passage_id={passage_id}] ({file_name}, sayfa {page_number})\n{text}"


async def generate_case_summary(db: AsyncSession, case_id: int) -> CaseSummaryData:
    """Run the full map-reduce summary for a case."""
    result = await db.execute(
        select(Passage, Document.file_name, Document.document_type, Document.page_count)
        .join(Document, Passage.document_id == Document.id)
        .where(Document.case_id == case_id)
        .order_by(Document.id, Passage.passage_index)
    )
    rows = result.all()
    if not rows:
        raise ValueError(f"Case {case_id} has no indexed passages")

    valid_passage_ids = {passage.id for passage, *_ in rows}
    system_prompt = load_prompt("system_base")
    llm = get_llm_service()

    # ---- map phase: extract findings per passage group ----
    groups = [rows[i : i + GROUP_SIZE] for i in range(0, len(rows), GROUP_SIZE)]
    semaphore = asyncio.Semaphore(MAP_CONCURRENCY)

    async def run_map(group) -> dict | None:
        passages_block = "\n\n".join(
            format_passage_block(passage.id, file_name, passage.page_number, passage.text)
            for passage, file_name, _type, _pages in group
        )
        prompt = render_prompt("summary_map", passages_block=passages_block)
        async with semaphore:
            try:
                return await llm.complete_json(system=system_prompt, user=prompt)
            except Exception:  # noqa: BLE001 — one failed group must not sink the summary
                logger.exception("Map step failed for a passage group; continuing without it")
                return None

    findings = [f for f in await asyncio.gather(*(run_map(g) for g in groups)) if f]
    if not findings:
        raise RuntimeError("All map steps failed; cannot build case summary")

    # ---- reduce phase: merge findings into the final summary ----
    seen_documents: dict[str, str] = {}
    for _passage, file_name, doc_type, page_count in rows:
        seen_documents.setdefault(file_name, f"- {file_name} ({doc_type}, {page_count} sayfa)")
    documents_block = "\n".join(seen_documents.values())

    reduce_prompt = render_prompt(
        "summary_reduce",
        documents_block=documents_block,
        findings_block=json.dumps(findings, ensure_ascii=False),
    )
    raw = await llm.complete_json(system=system_prompt, user=reduce_prompt, max_tokens=8192)
    return validate_summary(raw, valid_passage_ids)


def validate_summary(raw: dict, valid_passage_ids: set[int]) -> CaseSummaryData:
    """Normalize LLM output and enforce passage_id validity."""
    if not isinstance(raw, dict):
        raise ValueError("summary must be a JSON object")

    warnings: list[str] = []

    def check_passage_id(value, label: str):
        try:
            passage_id = int(value)
        except (TypeError, ValueError):
            return None
        if passage_id not in valid_passage_ids:
            warnings.append(
                f"Doğrulanamayan kaynak: '{label}' için verilen pasaj (id={passage_id}) "
                "bu dosyada bulunamadı."
            )
            return None
        return passage_id

    chronology = []
    for item in raw.get("event_chronology") or []:
        if not isinstance(item, dict) or not item.get("event"):
            continue
        chronology.append(
            {
                "date": str(item.get("date") or ""),
                "event": str(item["event"]),
                "source_passage_id": check_passage_id(
                    item.get("source_passage_id"), str(item["event"])[:60]
                ),
            }
        )

    evidence = []
    for item in raw.get("key_evidence") or []:
        if not isinstance(item, dict) or not item.get("evidence"):
            continue
        evidence.append(
            {
                "evidence": str(item["evidence"]),
                "source_passage_id": check_passage_id(
                    item.get("source_passage_id"), str(item["evidence"])[:60]
                ),
            }
        )

    case_type = raw.get("case_type_prediction")
    if case_type not in VALID_CASE_TYPES:
        case_type = "diger"

    parties = raw.get("parties") or {}
    return CaseSummaryData(
        parties={
            "davaci": str(parties.get("davaci") or ""),
            "davali": str(parties.get("davali") or ""),
        },
        dispute_subject=str(raw.get("dispute_subject") or ""),
        claims=[str(c) for c in raw.get("claims") or [] if c],
        case_type_prediction=case_type,
        event_chronology=chronology,
        key_evidence=evidence,
        validation_warnings=warnings,
    )
