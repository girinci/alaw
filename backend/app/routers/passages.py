"""Passage detail endpoint — backs the clickable citation panel."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import Document, Passage
from ..schemas import PassageOut

router = APIRouter(prefix="/api/passages", tags=["passages"])


@router.get("/{passage_id}", response_model=PassageOut)
async def get_passage(passage_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Passage, Document.file_name)
        .join(Document, Passage.document_id == Document.id)
        .where(Passage.id == passage_id)
    )
    row = result.first()
    if row is None:
        raise HTTPException(status_code=404, detail="Pasaj bulunamadı.")
    passage, file_name = row
    return PassageOut(
        id=passage.id,
        document_id=passage.document_id,
        file_name=file_name,
        page_number=passage.page_number,
        passage_index=passage.passage_index,
        text=passage.text,
    )
