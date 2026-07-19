"""Document upload, passage splitting and vector indexing (Module A)."""

import asyncio
import json
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..database import get_db
from ..models import Document, Passage
from ..schemas import DocumentOut, UploadResultOut
from ..services.passage_splitter import split_document
from ..services.pdf_service import extract_pages
from ..services.vector_store import get_vector_store
from .cases import get_case_or_404

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/cases", tags=["documents"])

ALLOWED_DOCUMENT_TYPES = {
    "dilekce",
    "cevap_dilekcesi",
    "sozlesme",
    "delil",
    "bilirkisi_raporu",
    "tanik_beyani",
    "diger",
}


@router.post("/{case_id}/documents", response_model=UploadResultOut, status_code=201)
async def upload_documents(
    case_id: int,
    files: list[UploadFile] = File(...),
    # JSON array of type labels, same order as files, e.g. '["dilekce","sozlesme"]'
    document_types: str = Form("[]"),
    db: AsyncSession = Depends(get_db),
):
    case = await get_case_or_404(case_id, db)
    settings = get_settings()

    try:
        type_labels = json.loads(document_types)
        if not isinstance(type_labels, list):
            raise ValueError
    except ValueError as error:
        raise HTTPException(
            status_code=422, detail="document_types geçerli bir JSON listesi olmalıdır."
        ) from error

    max_bytes = settings.max_upload_mb * 1024 * 1024
    upload_dir = Path(settings.upload_dir) / f"case_{case_id}"
    upload_dir.mkdir(parents=True, exist_ok=True)

    created_documents: list[Document] = []
    indexed_passages: list[dict] = []

    for position, upload in enumerate(files):
        file_name = Path(upload.filename or "belge.pdf").name
        if not file_name.lower().endswith(".pdf"):
            raise HTTPException(
                status_code=422, detail=f"Yalnızca PDF yüklenebilir: {file_name}"
            )
        content = await upload.read()
        if len(content) > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"{file_name} {settings.max_upload_mb}MB sınırını aşıyor.",
            )

        target_path = upload_dir / file_name
        target_path.write_bytes(content)

        # Heavy CPU/IO work (parsing + optional OCR) off the event loop
        try:
            pages = await asyncio.to_thread(extract_pages, str(target_path))
        except Exception as error:  # noqa: BLE001 — surface parse errors as 422
            raise HTTPException(
                status_code=422, detail=f"{file_name} okunamadı: geçersiz PDF."
            ) from error

        doc_type = (
            type_labels[position]
            if position < len(type_labels) and type_labels[position] in ALLOWED_DOCUMENT_TYPES
            else "diger"
        )
        document = Document(
            case_id=case_id,
            file_name=file_name,
            document_type=doc_type,
            page_count=len(pages),
        )
        db.add(document)
        await db.flush()  # assign document.id

        chunks = split_document(pages)
        for chunk in chunks:
            passage = Passage(
                document_id=document.id,
                page_number=chunk.page_number,
                passage_index=chunk.passage_index,
                text=chunk.text,
            )
            db.add(passage)
            await db.flush()  # assign passage.id for vector metadata
            indexed_passages.append(
                {
                    "passage_id": passage.id,
                    "case_id": case_id,
                    "document_id": document.id,
                    "file_name": file_name,
                    "page_number": chunk.page_number,
                    "text": chunk.text,
                }
            )
        created_documents.append(document)

    case.status = "uploaded"
    await db.commit()
    for document in created_documents:
        await db.refresh(document)

    # Embedding + indexing is CPU-bound; keep it off the event loop.
    # In demo mode we skip vector indexing entirely (no retrieval happens).
    if indexed_passages and not settings.demo_mode:
        await asyncio.to_thread(get_vector_store().add_passages, indexed_passages)

    return UploadResultOut(
        documents=[DocumentOut.model_validate(d) for d in created_documents],
        passage_count=len(indexed_passages),
    )
