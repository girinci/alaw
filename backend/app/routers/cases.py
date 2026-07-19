"""Case CRUD + case summary endpoints."""

import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..config import get_settings
from ..database import get_db
from ..models import Case, CaseSummary
from ..schemas import (
    CaseCreate,
    CaseDetailOut,
    CaseOut,
    CaseSummaryData,
    CaseSummaryOut,
    CaseSummaryUpdate,
)
from ..services.summary_service import generate_case_summary
from ..services.vector_store import get_vector_store

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/cases", tags=["cases"])


async def get_case_or_404(case_id: int, db: AsyncSession) -> Case:
    case = await db.get(Case, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Dava dosyası bulunamadı.")
    return case


@router.post("", response_model=CaseOut, status_code=201)
async def create_case(payload: CaseCreate, db: AsyncSession = Depends(get_db)):
    case = Case(title=payload.title, represented_party=payload.represented_party)
    db.add(case)
    await db.commit()
    await db.refresh(case)
    return case


@router.get("", response_model=list[CaseOut])
async def list_cases(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Case).order_by(Case.created_at.desc()))
    return result.scalars().all()


@router.get("/{case_id}", response_model=CaseDetailOut)
async def get_case(case_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Case).options(selectinload(Case.documents)).where(Case.id == case_id)
    )
    case = result.scalar_one_or_none()
    if case is None:
        raise HTTPException(status_code=404, detail="Dava dosyası bulunamadı.")
    return case


@router.delete("/{case_id}", status_code=204)
async def delete_case(case_id: int, db: AsyncSession = Depends(get_db)):
    case = await get_case_or_404(case_id, db)
    await db.delete(case)
    await db.commit()
    # Remove the case's passages from the vector index as well
    try:
        await asyncio.to_thread(get_vector_store().delete_case_passages, case_id)
    except Exception:  # noqa: BLE001 — index cleanup must not fail the delete
        logger.warning("Vector index cleanup failed for case %d", case_id, exc_info=True)


@router.get("/{case_id}/summary", response_model=CaseSummaryOut)
async def get_summary(case_id: int, db: AsyncSession = Depends(get_db)):
    """Return the case summary, generating it on first request."""
    case = await get_case_or_404(case_id, db)

    result = await db.execute(select(CaseSummary).where(CaseSummary.case_id == case_id))
    stored = result.scalar_one_or_none()
    if stored is not None:
        return CaseSummaryOut(
            case_id=case_id,
            summary=CaseSummaryData.model_validate(stored.summary_json),
            approved=stored.approved,
        )

    if get_settings().demo_mode:
        # In demo mode the seeded demo case already has a summary; other
        # cases cannot be analyzed because the LLM is disabled.
        raise HTTPException(
            status_code=400,
            detail="Demo modunda yeni dosya analizi yapılamaz. Örnek demo dosyasını kullanın.",
        )

    try:
        summary = await generate_case_summary(db, case_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    stored = CaseSummary(case_id=case_id, summary_json=summary.model_dump(), approved=False)
    db.add(stored)
    case.status = "summary_review"
    if summary.case_type_prediction:
        case.case_type = summary.case_type_prediction
    await db.commit()
    return CaseSummaryOut(case_id=case_id, summary=summary, approved=False)


@router.put("/{case_id}/summary", response_model=CaseSummaryOut)
async def update_summary(
    case_id: int, payload: CaseSummaryUpdate, db: AsyncSession = Depends(get_db)
):
    """Edit and/or approve the summary (human-in-the-loop gate)."""
    case = await get_case_or_404(case_id, db)
    result = await db.execute(select(CaseSummary).where(CaseSummary.case_id == case_id))
    stored = result.scalar_one_or_none()
    if stored is None:
        raise HTTPException(status_code=404, detail="Bu dosya için özet henüz oluşturulmadı.")

    stored.summary_json = payload.summary.model_dump()
    stored.approved = payload.approved
    case.case_type = payload.summary.case_type_prediction
    await db.commit()
    return CaseSummaryOut(case_id=case_id, summary=payload.summary, approved=stored.approved)
