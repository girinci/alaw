"""Split extracted document text into overlapping passages.

Passages are ~600 tokens with ~100 token overlap and never cross page
boundaries, so every passage carries an unambiguous page_number for the
citation panel. Token counts are estimated (≈1.4 tokens per whitespace
word for Turkish text) — exact tokenizer parity is not required here,
only stable, roughly-sized chunks.
"""

import re
from dataclasses import dataclass

TARGET_TOKENS = 600
OVERLAP_TOKENS = 100

# Sentence boundary: punctuation followed by whitespace and an uppercase
# letter or digit. Good enough for legal prose; falls back to word
# chunking when a "sentence" alone exceeds the target size.
_SENTENCE_RE = re.compile(r"(?<=[.!?;:])\s+(?=[A-ZÇĞİÖŞÜ0-9\"'(])")
_TOKENS_PER_WORD = 1.4


@dataclass
class PassageChunk:
    page_number: int
    passage_index: int
    text: str


def estimate_tokens(text: str) -> int:
    return max(1, round(len(text.split()) * _TOKENS_PER_WORD))


def _split_long_sentence(sentence: str, target_tokens: int) -> list[str]:
    """Hard-split an oversized sentence on word boundaries."""
    words = sentence.split()
    words_per_chunk = max(1, int(target_tokens / _TOKENS_PER_WORD))
    return [
        " ".join(words[i : i + words_per_chunk])
        for i in range(0, len(words), words_per_chunk)
    ]


def split_text(
    text: str,
    target_tokens: int = TARGET_TOKENS,
    overlap_tokens: int = OVERLAP_TOKENS,
) -> list[str]:
    """Split one page's text into overlapping, sentence-aware passages."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []

    sentences: list[str] = []
    for sentence in _SENTENCE_RE.split(text):
        if estimate_tokens(sentence) > target_tokens:
            sentences.extend(_split_long_sentence(sentence, target_tokens))
        else:
            sentences.append(sentence)

    passages: list[str] = []
    current: list[str] = []
    current_tokens = 0

    for sentence in sentences:
        sentence_tokens = estimate_tokens(sentence)
        if current and current_tokens + sentence_tokens > target_tokens:
            passages.append(" ".join(current))
            # Seed the next passage with trailing sentences as overlap
            overlap: list[str] = []
            overlap_size = 0
            for prev in reversed(current):
                prev_tokens = estimate_tokens(prev)
                if overlap_size + prev_tokens > overlap_tokens:
                    break
                overlap.insert(0, prev)
                overlap_size += prev_tokens
            current = overlap
            current_tokens = overlap_size
        current.append(sentence)
        current_tokens += sentence_tokens

    if current:
        passages.append(" ".join(current))

    # Drop a trailing passage that is pure overlap of the previous one
    if len(passages) >= 2 and passages[-1] in passages[-2]:
        passages.pop()

    return passages


def split_document(pages: list[tuple[int, str]]) -> list[PassageChunk]:
    """Split a whole document (list of (page_number, text)) into passages.

    passage_index is continuous across the document.
    """
    chunks: list[PassageChunk] = []
    index = 0
    for page_number, page_text in pages:
        for passage_text in split_text(page_text):
            chunks.append(
                PassageChunk(page_number=page_number, passage_index=index, text=passage_text)
            )
            index += 1
    return chunks
