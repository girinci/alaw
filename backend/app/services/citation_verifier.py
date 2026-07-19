"""Citation verification layer (Module C).

Two safeguards applied to every pipeline stage:
- Legislation citations must match an article actually retrieved via RAG
  for that stage; otherwise the item is flagged "doğrulanamadı".
- Document citations (passage_ids) must exist in this case; otherwise
  they are dropped and recorded as unverified.

Nothing is silently discarded: every failure is collected into the
unverified list stored on the PrepPackage and surfaced in the UI with a
warning badge.
"""

import re

from ..schemas import ArticleRef, UnverifiedCitation

# Common ways the model may refer to each statute we ship. Matching is
# lenient (substring, casefolded) because "TBK", "Türk Borçlar Kanunu"
# and "6098 sayılı Kanun" all mean the same statute.
KANUN_ALIASES: dict[str, set[str]] = {
    "6098": {"tbk", "türk borçlar kanunu", "borçlar kanunu", "6098"},
    "4857": {"iş kanunu", "is kanunu", "4857"},
    "6502": {"tkhk", "tüketicinin korunması", "tüketici kanunu", "6502"},
    "1475": {"1475", "mülga iş kanunu", "eski iş kanunu", "kıdem tazminatı"},
}

_DRAFT_CITATION_RE = re.compile(
    r"\(([^()]{2,60}?)\s+m\.?\s*(\d+[a-zçğıöşü]?(?:/[IVX0-9]+)?)\)", re.IGNORECASE
)


def _casefold(value: str) -> str:
    return value.strip().casefold()


def build_allowed_articles(articles: list[dict]) -> dict[str, set[str]]:
    """Map madde_no -> set of acceptable kanun name variants."""
    allowed: dict[str, set[str]] = {}
    for article in articles:
        names = {_casefold(article["kanun_adi"]), _casefold(str(article["kanun_no"]))}
        names |= {_casefold(a) for a in KANUN_ALIASES.get(str(article["kanun_no"]), set())}
        allowed.setdefault(str(article["madde_no"]), set()).update(names)
    return allowed


def article_is_allowed(kanun: str, madde_no: str, allowed: dict[str, set[str]]) -> bool:
    variants = allowed.get(str(madde_no).strip())
    if not variants:
        return False
    cited = _casefold(kanun)
    return any(cited in variant or variant in cited for variant in variants if variant)


def verify_article_ref(
    ref: dict | None,
    allowed: dict[str, set[str]],
    stage: str,
    context: str,
    unverified: list[UnverifiedCitation],
) -> ArticleRef | None:
    """Validate one {kanun, madde_no} citation; flag it when unverifiable."""
    if not ref or not isinstance(ref, dict) or not ref.get("madde_no"):
        return None
    kanun = str(ref.get("kanun") or "")
    madde_no = str(ref["madde_no"])
    if article_is_allowed(kanun, madde_no, allowed):
        return ArticleRef(kanun=kanun, madde_no=madde_no, dogrulanamadi=False)
    unverified.append(
        UnverifiedCitation(
            stage=stage,
            citation_type="legislation",
            citation=f"{kanun} m.{madde_no}",
            context=context[:200],
        )
    )
    return ArticleRef(kanun=kanun, madde_no=madde_no, dogrulanamadi=True)


def verify_passage_ids(
    ids,
    valid_ids: set[int],
    stage: str,
    context: str,
    unverified: list[UnverifiedCitation],
) -> list[int]:
    """Keep only passage_ids that belong to this case; record the rest."""
    verified: list[int] = []
    for raw in ids or []:
        try:
            passage_id = int(raw)
        except (TypeError, ValueError):
            continue
        if passage_id in valid_ids:
            verified.append(passage_id)
        else:
            unverified.append(
                UnverifiedCitation(
                    stage=stage,
                    citation_type="passage",
                    citation=f"passage_id={passage_id}",
                    context=context[:200],
                )
            )
    return verified


def verify_draft_citations(
    draft_text: str,
    allowed: dict[str, set[str]],
    unverified: list[UnverifiedCitation],
) -> None:
    """Scan inline citations like (TBK m.112) in the generated draft."""
    for match in _DRAFT_CITATION_RE.finditer(draft_text):
        kanun, madde_no = match.group(1), match.group(2)
        if not article_is_allowed(kanun, madde_no, allowed):
            unverified.append(
                UnverifiedCitation(
                    stage="draft",
                    citation_type="legislation",
                    citation=f"{kanun} m.{madde_no}",
                    context=draft_text[max(0, match.start() - 80) : match.end() + 80],
                )
            )
