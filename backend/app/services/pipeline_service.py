"""Four-stage preparation pipeline (Module C).

Context/cost management (Section 5): analysis stages never see raw
documents. Each stage runs its own tailored retrieval queries against
the case's passages (10-15 passages max) and receives the approved case
summary plus stage-specific prior outputs. Every passage carries its
passage_id and every article its kanun + madde_no; the citation
verification layer checks everything the model returns.
"""

import asyncio
import json
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Document, Passage
from ..schemas import (
    CaseSummaryData,
    CounterReport,
    MemoItem,
    ResearchMemo,
    StrengthItem,
    StrengthsWeaknesses,
    UnverifiedCitation,
    WeaknessItem,
)
from .citation_verifier import (
    build_allowed_articles,
    verify_article_ref,
    verify_draft_citations,
    verify_passage_ids,
)
from .llm_service import get_llm_service
from .mevzuat_retrieval import retrieve_for_case
from .prompt_loader import load_prompt, render_prompt
from .vector_store import get_vector_store

logger = logging.getLogger(__name__)

PASSAGES_PER_STAGE = 12

PARTY_LABELS = {"davaci": "davacı", "davali": "davalı", "unknown": "davacı"}

# Stage-specific document retrieval queries (Section 5): each stage looks
# at the case file through a different lens.
STAGE_DOC_QUERIES: dict[str, list[str]] = {
    "memo": [
        "talepler ve iddialar",
        "uyuşmazlığın konusu ve dayanak vakıalar",
    ],
    "strengths": [
        "deliller ve ispat araçları",
        "sözleşme hükümleri ve yükümlülükler",
        "tarafların iddia ve savunmaları",
    ],
    "counter": [
        "zamanaşımı süreleri ve önemli tarihler",
        "sözleşme hükümleri ve özel şartlar",
        "usul itirazları görev yetki husumet arabuluculuk",
        "eksik veya çekişmeli deliller",
    ],
}


async def get_valid_passage_ids(db: AsyncSession, case_id: int) -> set[int]:
    result = await db.execute(
        select(Passage.id)
        .join(Document, Passage.document_id == Document.id)
        .where(Document.case_id == case_id)
    )
    return {row[0] for row in result.all()}


async def retrieve_stage_passages(
    case_id: int, stage: str, summary: CaseSummaryData, top_k_total: int = PASSAGES_PER_STAGE
) -> list[dict]:
    """Merge multi-query passage retrieval for a stage, dedup by passage_id."""
    queries = list(STAGE_DOC_QUERIES[stage])
    if summary.dispute_subject:
        queries.insert(0, summary.dispute_subject)
    store = get_vector_store()
    per_query = max(4, top_k_total // len(queries) + 2)

    merged: dict[int, dict] = {}
    for query in queries:
        hits = await asyncio.to_thread(store.query_documents, case_id, query, per_query)
        for hit in hits:
            passage_id = hit["metadata"]["passage_id"]
            existing = merged.get(passage_id)
            if existing is None or (hit["similarity"] or 0) > (existing["similarity"] or 0):
                merged[passage_id] = hit
    ranked = sorted(merged.values(), key=lambda h: h["similarity"] or 0, reverse=True)
    return ranked[:top_k_total]


def format_passages_block(passages: list[dict]) -> str:
    if not passages:
        return "(ilgili pasaj bulunamadı)"
    return "\n\n".join(
        f"[passage_id={p['metadata']['passage_id']}] "
        f"({p['metadata']['file_name']}, sayfa {p['metadata']['page_number']})\n{p['text']}"
        for p in passages
    )


def format_articles_block(articles: list[dict]) -> str:
    if not articles:
        return "(mevzuat sonucu bulunamadı — mevzuat veritabanının yüklendiğinden emin olun)"
    return "\n\n".join(
        f"[{a['kanun_adi']} ({a['kanun_no']}) m.{a['madde_no']}]\n{a['text']}"
        for a in articles
    )


def _summary_block(summary: CaseSummaryData) -> str:
    return json.dumps(
        summary.model_dump(exclude={"validation_warnings"}), ensure_ascii=False
    )


# ---------------- Stage 1: research memo ----------------

async def run_memo_stage(
    summary: CaseSummaryData,
    represented_party: str,
    case_id: int,
    articles: list[dict],
    valid_passage_ids: set[int],
) -> tuple[ResearchMemo, list[UnverifiedCitation]]:
    passages = await retrieve_stage_passages(case_id, "memo", summary)
    prompt = render_prompt(
        "stage1_memo",
        represented_party=PARTY_LABELS.get(represented_party, "davacı"),
        summary_block=_summary_block(summary),
        articles_block=format_articles_block(articles),
        passages_block=format_passages_block(passages),
    )
    raw = await get_llm_service().complete_json(
        system=load_prompt("system_base"), user=prompt, max_tokens=8192
    )

    allowed = build_allowed_articles(articles)
    unverified: list[UnverifiedCitation] = []
    items: list[MemoItem] = []
    for raw_item in raw.get("memo_items") or []:
        if not isinstance(raw_item, dict) or not raw_item.get("madde_no"):
            continue
        context = str(raw_item.get("why_relevant") or "")
        ref = verify_article_ref(
            {"kanun": raw_item.get("kanun"), "madde_no": raw_item.get("madde_no")},
            allowed,
            "memo",
            context,
            unverified,
        )
        items.append(
            MemoItem(
                kanun=str(raw_item.get("kanun") or ""),
                madde_no=str(raw_item["madde_no"]),
                why_relevant=context,
                connection_to_case=str(raw_item.get("connection_to_case") or ""),
                related_passage_ids=verify_passage_ids(
                    raw_item.get("related_passage_ids"),
                    valid_passage_ids,
                    "memo",
                    context,
                    unverified,
                ),
                dogrulanamadi=bool(ref and ref.dogrulanamadi),
            )
        )
    return ResearchMemo(memo_items=items), unverified


# ---------------- Stage 2: strengths & weaknesses ----------------

async def run_strengths_stage(
    summary: CaseSummaryData,
    represented_party: str,
    case_id: int,
    memo: ResearchMemo,
    articles: list[dict],
    valid_passage_ids: set[int],
) -> tuple[StrengthsWeaknesses, list[UnverifiedCitation]]:
    passages = await retrieve_stage_passages(case_id, "strengths", summary)
    prompt = render_prompt(
        "stage2_strengths",
        represented_party=PARTY_LABELS.get(represented_party, "davacı"),
        summary_block=_summary_block(summary),
        memo_block=memo.model_dump_json(),
        articles_block=format_articles_block(articles),
        passages_block=format_passages_block(passages),
    )
    raw = await get_llm_service().complete_json(
        system=load_prompt("system_base"), user=prompt, max_tokens=8192
    )

    allowed = build_allowed_articles(articles)
    unverified: list[UnverifiedCitation] = []
    strengths: list[StrengthItem] = []
    for raw_item in raw.get("strengths") or []:
        if not isinstance(raw_item, dict) or not raw_item.get("finding"):
            continue
        finding = str(raw_item["finding"])
        strengths.append(
            StrengthItem(
                finding=finding,
                supporting_article=verify_article_ref(
                    raw_item.get("supporting_article"),
                    allowed,
                    "strengths_weaknesses",
                    finding,
                    unverified,
                ),
                source_passage_ids=verify_passage_ids(
                    raw_item.get("source_passage_ids"),
                    valid_passage_ids,
                    "strengths_weaknesses",
                    finding,
                    unverified,
                ),
            )
        )
    weaknesses: list[WeaknessItem] = []
    for raw_item in raw.get("weaknesses") or []:
        if not isinstance(raw_item, dict) or not raw_item.get("finding"):
            continue
        finding = str(raw_item["finding"])
        weaknesses.append(
            WeaknessItem(
                finding=finding,
                risk_explanation=str(raw_item.get("risk_explanation") or ""),
                source_passage_ids=verify_passage_ids(
                    raw_item.get("source_passage_ids"),
                    valid_passage_ids,
                    "strengths_weaknesses",
                    finding,
                    unverified,
                ),
            )
        )
    return StrengthsWeaknesses(strengths=strengths, weaknesses=weaknesses), unverified


# ---------------- Stage 3: counter-argument report ----------------

COUNTER_EXTRA_MEVZUAT_QUERIES = [
    "zamanaşımı süreleri ve hak düşürücü süreler",
    "usul şartları arabuluculuk görevli mahkeme itirazlar",
]


async def run_counter_stage(
    summary: CaseSummaryData,
    represented_party: str,
    case_id: int,
    strengths: StrengthsWeaknesses,
    articles: list[dict],
    valid_passage_ids: set[int],
) -> tuple[CounterReport, list[UnverifiedCitation]]:
    passages = await retrieve_stage_passages(case_id, "counter", summary)
    prompt = render_prompt(
        "stage3_counter",
        represented_party=PARTY_LABELS.get(represented_party, "davacı"),
        summary_block=_summary_block(summary),
        strengths_block=strengths.model_dump_json(),
        articles_block=format_articles_block(articles),
        passages_block=format_passages_block(passages),
    )
    raw = await get_llm_service().complete_json(
        system=load_prompt("system_base"), user=prompt, max_tokens=8192
    )

    allowed = build_allowed_articles(articles)
    unverified: list[UnverifiedCitation] = []
    report = CounterReport()
    for raw_item in raw.get("counter_arguments") or []:
        if not isinstance(raw_item, dict) or not raw_item.get("argument"):
            continue
        argument = str(raw_item["argument"])
        try:
            rating = min(5, max(1, int(raw_item.get("strength_rating") or 3)))
        except (TypeError, ValueError):
            rating = 3
        report.counter_arguments.append(
            {
                "argument": argument,
                "supporting_article": verify_article_ref(
                    raw_item.get("supporting_article"), allowed, "counter_arguments",
                    argument, unverified,
                ),
                "strength_rating": rating,
                "suggested_response": str(raw_item.get("suggested_response") or ""),
                "source_passage_ids": verify_passage_ids(
                    raw_item.get("source_passage_ids"), valid_passage_ids,
                    "counter_arguments", argument, unverified,
                ),
            }
        )
    for raw_item in raw.get("procedural_objections") or []:
        if not isinstance(raw_item, dict) or not raw_item.get("explanation"):
            continue
        explanation = str(raw_item["explanation"])
        report.procedural_objections.append(
            {
                "objection_type": str(raw_item.get("objection_type") or "diger"),
                "explanation": explanation,
                "supporting_article": verify_article_ref(
                    raw_item.get("supporting_article"), allowed, "counter_arguments",
                    explanation, unverified,
                ),
            }
        )
    for raw_item in raw.get("missing_evidence_risks") or []:
        if not isinstance(raw_item, dict) or not raw_item.get("risk"):
            continue
        report.missing_evidence_risks.append(
            {
                "risk": str(raw_item["risk"]),
                "explanation": str(raw_item.get("explanation") or ""),
            }
        )
    # Re-validate through pydantic (counter items were built as dicts)
    report = CounterReport.model_validate(report.model_dump())
    return report, unverified


# ---------------- Stage 4: draft document ----------------

DRAFT_TYPE_INSTRUCTIONS = {
    "dilekce": (
        "dilekçe taslağı — a Turkish court petition draft with the customary "
        "sections (mahkeme başlığı, taraflar, konu, açıklamalar, hukuki nedenler, "
        "hukuki deliller, sonuç ve istem)"
    ),
    "degerlendirme_notu": (
        "değerlendirme notu — an internal case assessment note for the file "
        "(özet, hukuki durum, riskler, strateji önerileri, sonuç)"
    ),
}

DRAFT_DISCLAIMER = (
    "Bu bir yapay zeka taslağıdır; kullanılmadan önce hukukçu tarafından "
    "gözden geçirilmelidir."
)


async def run_draft_stage(
    summary: CaseSummaryData,
    represented_party: str,
    draft_type: str,
    memo: ResearchMemo,
    strengths: StrengthsWeaknesses,
    counter: CounterReport,
    articles: list[dict],
) -> tuple[str, list[UnverifiedCitation]]:
    prompt = render_prompt(
        "stage4_draft",
        draft_type_instruction=DRAFT_TYPE_INSTRUCTIONS[draft_type],
        represented_party=PARTY_LABELS.get(represented_party, "davacı"),
        summary_block=_summary_block(summary),
        memo_block=memo.model_dump_json(),
        strengths_block=strengths.model_dump_json(),
        counter_block=counter.model_dump_json(),
    )
    text = await get_llm_service().complete(
        system=load_prompt("system_base"), user=prompt, max_tokens=8192, temperature=0.3
    )
    text = text.strip()
    if not text.startswith(DRAFT_DISCLAIMER):
        text = DRAFT_DISCLAIMER + "\n\n" + text

    unverified: list[UnverifiedCitation] = []
    verify_draft_citations(text, build_allowed_articles(articles), unverified)
    return text, unverified


# ---------------- Mevzuat retrieval for the pipeline ----------------

async def retrieve_pipeline_articles(summary: CaseSummaryData) -> tuple[list[dict], list[dict]]:
    """Returns (core_articles, counter_stage_articles).

    The counter stage widens retrieval with zamanaşımı/usul queries on top
    of the core set.
    """
    core = await asyncio.to_thread(retrieve_for_case, summary)
    widened = await asyncio.to_thread(
        retrieve_for_case, summary, COUNTER_EXTRA_MEVZUAT_QUERIES
    )
    merged: dict[tuple[str, str], dict] = {
        (a["kanun_no"], a["madde_no"]): a for a in widened
    }
    for article in core:
        merged.setdefault((article["kanun_no"], article["madde_no"]), article)
    return core, list(merged.values())
