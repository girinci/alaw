"""Legislation retrieval (Module B).

retrieve_articles() answers a single query against the "mevzuat"
collection, optionally narrowed to the statutes that matter for the
case type. retrieve_for_case() fans out 3-4 stage-specific queries
built from the case summary and merges/deduplicates the results —
multi-query retrieval covers different facets of the dispute better
than one long query.
"""

from ..schemas import CaseSummaryData
from .vector_store import VectorStore, get_vector_store

# Which statutes are plausibly relevant per predicted case type.
# Missing keys (aile, diger) mean: search all statutes.
CASE_TYPE_KANUN_MAP: dict[str, list[str]] = {
    "is_hukuku": ["4857", "1475", "6098"],
    "borclar": ["6098"],
    "kira": ["6098"],
    "tuketici": ["6502", "6098"],
}


def retrieve_articles(
    query: str,
    case_type: str | None = None,
    top_k: int = 8,
    store: VectorStore | None = None,
) -> list[dict]:
    """Return [{kanun_adi, kanun_no, madde_no, text, similarity_score}]."""
    store = store or get_vector_store()
    where = None
    kanun_filter = CASE_TYPE_KANUN_MAP.get(case_type or "")
    if kanun_filter:
        where = {"kanun_no": {"$in": kanun_filter}}
    hits = store.query_articles(query, top_k=top_k, where=where)
    return [
        {
            "kanun_adi": hit["metadata"]["kanun_adi"],
            "kanun_no": hit["metadata"]["kanun_no"],
            "madde_no": hit["metadata"]["madde_no"],
            "text": hit["text"],
            "similarity_score": hit["similarity"],
        }
        for hit in hits
    ]


def build_queries_from_summary(summary: CaseSummaryData, extra_queries: list[str] | None = None) -> list[str]:
    """Compose 3-4 retrieval queries from dispute subject, claims and events."""
    queries: list[str] = []
    if summary.dispute_subject:
        queries.append(summary.dispute_subject)
    if summary.claims:
        queries.append("Talepler: " + "; ".join(summary.claims[:6]))
    events = [item.event for item in summary.event_chronology[:6] if item.event]
    if events:
        queries.append("Olaylar: " + "; ".join(events))
    for query in extra_queries or []:
        queries.append(query)
    return queries[:4] if not extra_queries else queries


def retrieve_for_case(
    summary: CaseSummaryData,
    extra_queries: list[str] | None = None,
    top_k_per_query: int = 8,
    store: VectorStore | None = None,
) -> list[dict]:
    """Multi-query retrieval merged and deduplicated by (kanun_no, madde_no),
    keeping the best similarity score, sorted best-first."""
    merged: dict[tuple[str, str], dict] = {}
    for query in build_queries_from_summary(summary, extra_queries):
        for article in retrieve_articles(
            query,
            case_type=summary.case_type_prediction,
            top_k=top_k_per_query,
            store=store,
        ):
            key = (article["kanun_no"], article["madde_no"])
            existing = merged.get(key)
            if existing is None or (article["similarity_score"] or 0) > (
                existing["similarity_score"] or 0
            ):
                merged[key] = article
    return sorted(
        merged.values(), key=lambda a: a["similarity_score"] or 0, reverse=True
    )
