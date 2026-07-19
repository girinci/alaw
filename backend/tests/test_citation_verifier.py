"""Tests for the citation verification layer (quality reqs. 8e, 8f)."""

from app.services.citation_verifier import (
    build_allowed_articles,
    verify_article_ref,
    verify_draft_citations,
    verify_passage_ids,
)

RETRIEVED_ARTICLES = [
    {"kanun_adi": "TÜRK BORÇLAR KANUNU", "kanun_no": "6098", "madde_no": "112", "text": "..."},
    {"kanun_adi": "İŞ KANUNU", "kanun_no": "4857", "madde_no": "41", "text": "..."},
]


def allowed():
    return build_allowed_articles(RETRIEVED_ARTICLES)


# ---- legislation citations (8e) ----

def test_retrieved_article_verifies_with_full_name():
    unverified = []
    ref = verify_article_ref(
        {"kanun": "Türk Borçlar Kanunu", "madde_no": "112"}, allowed(), "memo", "ctx", unverified
    )
    assert ref is not None and not ref.dogrulanamadi
    assert unverified == []


def test_retrieved_article_verifies_with_abbreviation():
    unverified = []
    ref = verify_article_ref(
        {"kanun": "TBK", "madde_no": "112"}, allowed(), "memo", "ctx", unverified
    )
    assert ref is not None and not ref.dogrulanamadi


def test_unretrieved_article_is_flagged_dogrulanamadi():
    unverified = []
    ref = verify_article_ref(
        {"kanun": "TBK", "madde_no": "999"}, allowed(), "memo", "bağlam metni", unverified
    )
    assert ref is not None and ref.dogrulanamadi
    assert len(unverified) == 1
    assert unverified[0].citation == "TBK m.999"
    assert unverified[0].citation_type == "legislation"


def test_wrong_statute_for_existing_madde_is_flagged():
    # madde 41 exists but belongs to İş Kanunu, not TKHK
    unverified = []
    ref = verify_article_ref(
        {"kanun": "TKHK", "madde_no": "41"}, allowed(), "memo", "ctx", unverified
    )
    assert ref is not None and ref.dogrulanamadi


def test_missing_ref_returns_none():
    unverified = []
    assert verify_article_ref(None, allowed(), "memo", "ctx", unverified) is None
    assert verify_article_ref({}, allowed(), "memo", "ctx", unverified) is None
    assert unverified == []


# ---- passage citations (8f) ----

def test_valid_passage_ids_pass_through():
    unverified = []
    result = verify_passage_ids([1, "2", 3], {1, 2, 3}, "memo", "ctx", unverified)
    assert result == [1, 2, 3]
    assert unverified == []


def test_foreign_passage_ids_are_dropped_and_recorded():
    unverified = []
    result = verify_passage_ids([1, 42], {1, 2}, "memo", "ctx", unverified)
    assert result == [1]
    assert len(unverified) == 1
    assert unverified[0].citation == "passage_id=42"
    assert unverified[0].citation_type == "passage"


def test_garbage_passage_ids_are_ignored():
    unverified = []
    assert verify_passage_ids(["abc", None], {1}, "memo", "ctx", unverified) == []


# ---- draft inline citations ----

def test_draft_citation_scan_flags_unknown_articles():
    unverified = []
    draft = (
        "Davalının sorumluluğu (TBK m.112) kapsamındadır. "
        "Ayrıca fazla çalışma ücreti (İş Kanunu m.41) talep edilmiştir. "
        "Uydurma atıf (TMK m.700) ise doğrulanamamalıdır."
    )
    verify_draft_citations(draft, allowed(), unverified)
    assert len(unverified) == 1
    assert "700" in unverified[0].citation
