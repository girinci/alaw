"""Tests for RAG retrieval over the mevzuat collection (quality req. 8c).

A deterministic keyword-count embedding replaces sentence-transformers so
the tests run fast and offline while still exercising real ChromaDB
similarity search and metadata filtering.
"""

import pytest

from app.services.mevzuat_retrieval import retrieve_articles, retrieve_for_case
from app.services.vector_store import VectorStore
from app.schemas import CaseSummaryData

VOCAB = [
    "kıdem",
    "tazminat",
    "zamanaşımı",
    "fazla",
    "çalışma",
    "kira",
    "ayıplı",
    "mal",
    "fesih",
    "ücret",
]


class KeywordEmbedding:
    """Deterministic embedding: counts of vocabulary words in the text."""

    def __call__(self, input):  # noqa: A002 — chroma requires the name "input"
        vectors = []
        for text in input:
            lowered = text.lower()
            vector = [float(lowered.count(word)) for word in VOCAB]
            # Avoid the zero vector (undefined cosine similarity)
            vector.append(1.0)
            vectors.append(vector)
        return vectors

    # chromadb >=1.0 embedding-function protocol
    def embed_query(self, input):  # noqa: A002
        return self(input)

    def embed_documents(self, input):  # noqa: A002
        return self(input)

    @staticmethod
    def name() -> str:
        return "keyword-test-embedding"

    def is_legacy(self) -> bool:  # chroma >=0.5 compatibility probe
        return False


ARTICLES = [
    {
        "kanun_adi": "MÜLGA İŞ KANUNU - KIDEM TAZMİNATI",
        "kanun_no": "1475",
        "madde_no": "14",
        "text": "İşçiye her tam yıl için kıdem tazminatı ödenir. Kıdem tazminatı zamanaşımı beş yıldır.",
    },
    {
        "kanun_adi": "İŞ KANUNU",
        "kanun_no": "4857",
        "madde_no": "41",
        "text": "Fazla çalışma haftalık kırkbeş saati aşan çalışmalardır; ücret yüzde elli zamlı ödenir.",
    },
    {
        "kanun_adi": "TÜRK BORÇLAR KANUNU",
        "kanun_no": "6098",
        "madde_no": "315",
        "text": "Kiracı kira bedelini ödemezse kiraya veren süre verip sözleşmeyi feshedebilir.",
    },
    {
        "kanun_adi": "TÜKETİCİNİN KORUNMASI HAKKINDA KANUN",
        "kanun_no": "6502",
        "madde_no": "11",
        "text": "Ayıplı mal durumunda tüketici seçimlik haklarını kullanabilir.",
    },
]


@pytest.fixture
def store(tmp_path):
    store = VectorStore(chroma_dir=str(tmp_path / "chroma"), embedding_function=KeywordEmbedding())
    store.add_articles(ARTICLES)
    return store


def test_retrieval_ranks_relevant_article_first(store):
    results = retrieve_articles("kıdem tazminatı alacağı", top_k=4, store=store)
    assert results[0]["kanun_no"] == "1475"
    assert results[0]["madde_no"] == "14"
    assert results[0]["similarity_score"] is not None


def test_case_type_filter_restricts_statutes(store):
    # borclar -> only TBK (6098) may be returned even for a consumer query
    results = retrieve_articles("ayıplı mal", case_type="borclar", top_k=4, store=store)
    assert results, "filtered retrieval should still return TBK articles"
    assert {r["kanun_no"] for r in results} == {"6098"}


def test_multi_query_retrieval_merges_and_dedupes(store):
    summary = CaseSummaryData(
        dispute_subject="Kıdem tazminatı ve fazla çalışma ücreti uyuşmazlığı",
        claims=["Kıdem tazminatı", "Fazla çalışma ücreti"],
        case_type_prediction="is_hukuku",
    )
    results = retrieve_for_case(summary, top_k_per_query=4, store=store)
    keys = [(r["kanun_no"], r["madde_no"]) for r in results]
    assert len(keys) == len(set(keys)), "results must be deduplicated"
    assert ("1475", "14") in keys
    assert ("4857", "41") in keys
    # is_hukuku filter excludes the TKHK article
    assert all(k != "6502" for k, _ in keys)
    # sorted best-first
    scores = [r["similarity_score"] for r in results]
    assert scores == sorted(scores, reverse=True)
