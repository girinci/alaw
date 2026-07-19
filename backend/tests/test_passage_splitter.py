"""Tests for passage splitting (quality requirement 8a)."""

from app.services.passage_splitter import (
    OVERLAP_TOKENS,
    TARGET_TOKENS,
    estimate_tokens,
    split_document,
    split_text,
)

SENTENCE = (
    "Davacı işçi, iş sözleşmesinin haksız feshedildiğini ileri sürerek kıdem ve "
    "ihbar tazminatı ile fazla mesai alacaklarının davalıdan tahsilini talep etmiştir. "
)


def make_text(sentence_count: int) -> str:
    return SENTENCE * sentence_count


def test_empty_text_returns_no_passages():
    assert split_text("") == []
    assert split_text("   \n\t  ") == []


def test_short_text_returns_single_passage():
    passages = split_text(make_text(2))
    assert len(passages) == 1
    assert "kıdem" in passages[0]


def test_long_text_is_split_into_multiple_passages():
    passages = split_text(make_text(60))
    assert len(passages) > 1
    # No passage should grossly exceed the target size (allow one sentence slack)
    slack = estimate_tokens(SENTENCE)
    for passage in passages:
        assert estimate_tokens(passage) <= TARGET_TOKENS + slack


def test_consecutive_passages_overlap():
    passages = split_text(make_text(60))
    for previous, current in zip(passages, passages[1:]):
        # The start of each passage repeats the tail of the previous one
        overlap_probe = current[:80]
        assert overlap_probe in previous


def test_oversized_single_sentence_is_hard_split():
    words = "sözleşme " * 2000  # one giant "sentence" without punctuation
    passages = split_text(words)
    assert len(passages) > 1


def test_split_document_keeps_page_numbers_and_continuous_index():
    pages = [(1, make_text(40)), (2, ""), (3, make_text(40))]
    chunks = split_document(pages)
    assert chunks, "expected passages from non-empty pages"
    # Page 2 is empty -> no chunk carries page_number 2
    assert {c.page_number for c in chunks} == {1, 3}
    # passage_index is continuous across the whole document
    assert [c.passage_index for c in chunks] == list(range(len(chunks)))
    # Passages never cross page boundaries: chunks are grouped by page
    page_sequence = [c.page_number for c in chunks]
    assert page_sequence == sorted(page_sequence)


def test_overlap_constant_is_smaller_than_target():
    assert OVERLAP_TOKENS < TARGET_TOKENS
