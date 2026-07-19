"""Legislation article lookup — backs the citation hover popover."""

import asyncio

from fastapi import APIRouter, HTTPException, Query

from ..services.citation_verifier import KANUN_ALIASES, _casefold
from ..services.vector_store import MEVZUAT_COLLECTION, get_vector_store

router = APIRouter(prefix="/api/mevzuat", tags=["mevzuat"])


def _resolve_kanun_no(kanun: str) -> str | None:
    cited = _casefold(kanun)
    if cited in KANUN_ALIASES:
        return cited
    for kanun_no, aliases in KANUN_ALIASES.items():
        if any(cited in alias or alias in cited for alias in aliases):
            return kanun_no
    return None


def _fetch_article(kanun_no: str, madde_no: str) -> dict | None:
    # Plain get-by-id needs no embeddings, so skip the (expensive)
    # sentence-transformers embedding function entirely.
    try:
        collection = get_vector_store().client.get_collection(MEVZUAT_COLLECTION)
    except Exception:  # noqa: BLE001 — collection not ingested yet
        return None
    result = collection.get(ids=[f"{kanun_no}-m{madde_no}"])
    if not result["ids"]:
        return None
    return {
        "kanun_adi": result["metadatas"][0]["kanun_adi"],
        "kanun_no": result["metadatas"][0]["kanun_no"],
        "madde_no": result["metadatas"][0]["madde_no"],
        "text": result["documents"][0],
    }


@router.get("/article")
async def get_article(kanun: str = Query(...), madde_no: str = Query(...)):
    kanun_no = _resolve_kanun_no(kanun)
    if kanun_no is None:
        raise HTTPException(status_code=404, detail="Kanun tanınamadı.")
    article = await asyncio.to_thread(_fetch_article, kanun_no, madde_no.strip())
    if article is None:
        raise HTTPException(status_code=404, detail="Madde mevzuat veritabanında bulunamadı.")
    return article
