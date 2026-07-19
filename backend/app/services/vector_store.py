"""ChromaDB wrapper: one persisted client, two collections.

- "documents": case document passages (metadata: case_id, document_id,
  file_name, page_number, passage_id)
- "mevzuat":   legislation articles (metadata: kanun_adi, kanun_no, madde_no)

The embedding function (sentence-transformers, multilingual) is loaded
lazily on first use because the model download/startup is expensive.
Tests inject a lightweight fake embedding function instead.
"""

from functools import lru_cache

from ..config import get_settings

DOCUMENTS_COLLECTION = "documents"
MEVZUAT_COLLECTION = "mevzuat"


class VectorStore:
    def __init__(self, chroma_dir: str | None = None, embedding_function=None):
        self._chroma_dir = chroma_dir or get_settings().chroma_dir
        self._embedding_function = embedding_function
        self._client = None

    # ---------- lazy init ----------

    @property
    def client(self):
        if self._client is None:
            import chromadb

            self._client = chromadb.PersistentClient(path=self._chroma_dir)
        return self._client

    @property
    def embedding_function(self):
        if self._embedding_function is None:
            from chromadb.utils.embedding_functions import (
                SentenceTransformerEmbeddingFunction,
            )

            self._embedding_function = SentenceTransformerEmbeddingFunction(
                model_name=get_settings().embedding_model
            )
        return self._embedding_function

    def _collection(self, name: str):
        return self.client.get_or_create_collection(
            name=name,
            embedding_function=self.embedding_function,
            metadata={"hnsw:space": "cosine"},
        )

    # ---------- documents collection ----------

    def add_passages(self, passages: list[dict]) -> None:
        """Index case passages.

        Each dict: {passage_id, case_id, document_id, file_name,
        page_number, text}
        """
        if not passages:
            return
        collection = self._collection(DOCUMENTS_COLLECTION)
        collection.add(
            ids=[f"passage-{p['passage_id']}" for p in passages],
            documents=[p["text"] for p in passages],
            metadatas=[
                {
                    "passage_id": p["passage_id"],
                    "case_id": p["case_id"],
                    "document_id": p["document_id"],
                    "file_name": p["file_name"],
                    "page_number": p["page_number"],
                }
                for p in passages
            ],
        )

    def query_documents(self, case_id: int, query: str, top_k: int = 10) -> list[dict]:
        """Retrieve the most relevant passages of one case for a query."""
        collection = self._collection(DOCUMENTS_COLLECTION)
        result = collection.query(
            query_texts=[query],
            n_results=top_k,
            where={"case_id": case_id},
        )
        return _flatten_query_result(result)

    def delete_case_passages(self, case_id: int) -> None:
        collection = self._collection(DOCUMENTS_COLLECTION)
        collection.delete(where={"case_id": case_id})

    # ---------- mevzuat collection ----------

    def add_articles(self, articles: list[dict]) -> None:
        """Index legislation articles.

        Each dict: {kanun_adi, kanun_no, madde_no, text}
        """
        if not articles:
            return
        collection = self._collection(MEVZUAT_COLLECTION)
        collection.upsert(
            ids=[f"{a['kanun_no']}-m{a['madde_no']}" for a in articles],
            documents=[a["text"] for a in articles],
            metadatas=[
                {
                    "kanun_adi": a["kanun_adi"],
                    "kanun_no": a["kanun_no"],
                    "madde_no": a["madde_no"],
                }
                for a in articles
            ],
        )

    def query_articles(self, query: str, top_k: int = 8, where: dict | None = None) -> list[dict]:
        collection = self._collection(MEVZUAT_COLLECTION)
        result = collection.query(query_texts=[query], n_results=top_k, where=where)
        return _flatten_query_result(result)

    def mevzuat_count(self) -> int:
        return self._collection(MEVZUAT_COLLECTION).count()


def _flatten_query_result(result: dict) -> list[dict]:
    """Convert chroma's column-oriented query result into a list of dicts."""
    items: list[dict] = []
    if not result.get("ids") or not result["ids"][0]:
        return items
    for i in range(len(result["ids"][0])):
        distance = result["distances"][0][i] if result.get("distances") else None
        items.append(
            {
                "id": result["ids"][0][i],
                "text": result["documents"][0][i],
                "metadata": result["metadatas"][0][i],
                # cosine distance -> similarity in [0, 1]
                "similarity": None if distance is None else round(1.0 - distance, 4),
            }
        )
    return items


@lru_cache
def get_vector_store() -> VectorStore:
    return VectorStore()
