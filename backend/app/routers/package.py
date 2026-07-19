"""Preparation package retrieval, draft generation and PDF export."""

import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..database import get_db
from ..models import CaseSummary, PrepPackage
from ..schemas import (
    CaseSummaryData,
    CounterReport,
    DraftRequest,
    PrepPackageOut,
    ResearchMemo,
    StrengthsWeaknesses,
    UnverifiedCitation,
)
from ..services import pipeline_service
from ..services.demo_service import load_demo_fixture
from .cases import get_case_or_404

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/cases", tags=["package"])


async def get_latest_package(case_id: int, db: AsyncSession) -> PrepPackage:
    result = await db.execute(
        select(PrepPackage)
        .where(PrepPackage.case_id == case_id)
        .order_by(PrepPackage.created_at.desc(), PrepPackage.id.desc())
    )
    package = result.scalars().first()
    if package is None:
        raise HTTPException(
            status_code=404, detail="Bu dosya için hazırlık paketi henüz oluşturulmadı."
        )
    return package


def package_to_schema(package: PrepPackage) -> PrepPackageOut:
    return PrepPackageOut(
        id=package.id,
        case_id=package.case_id,
        research_memo=(
            ResearchMemo.model_validate(package.research_memo_json)
            if package.research_memo_json
            else None
        ),
        strengths_weaknesses=(
            StrengthsWeaknesses.model_validate(package.strengths_weaknesses_json)
            if package.strengths_weaknesses_json
            else None
        ),
        counter_arguments=(
            CounterReport.model_validate(package.counter_arguments_json)
            if package.counter_arguments_json
            else None
        ),
        draft_text=package.draft_text,
        unverified_citations=[
            UnverifiedCitation.model_validate(u)
            for u in package.unverified_citations_json or []
        ],
        created_at=package.created_at,
    )


@router.get("/{case_id}/package", response_model=PrepPackageOut)
async def get_package(case_id: int, db: AsyncSession = Depends(get_db)):
    await get_case_or_404(case_id, db)
    package = await get_latest_package(case_id, db)
    return package_to_schema(package)


@router.get("/{case_id}/package/pdf")
async def download_package_pdf(case_id: int, db: AsyncSession = Depends(get_db)):
    from ..services.pdf_export import build_package_pdf

    case = await get_case_or_404(case_id, db)
    package = await get_latest_package(case_id, db)
    result = await db.execute(select(CaseSummary).where(CaseSummary.case_id == case_id))
    stored_summary = result.scalar_one_or_none()
    summary_json = stored_summary.summary_json if stored_summary else {}

    path = await asyncio.to_thread(build_package_pdf, case, summary_json, package)
    package.pdf_path = str(path)
    await db.commit()
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=f"alaw_hazirlik_paketi_{case_id}.pdf",
    )


@router.post("/{case_id}/draft", response_model=PrepPackageOut)
async def generate_draft(
    case_id: int, payload: DraftRequest, db: AsyncSession = Depends(get_db)
):
    case = await get_case_or_404(case_id, db)
    package = await get_latest_package(case_id, db)

    if get_settings().demo_mode:
        fixture = load_demo_fixture("prep_package") or {}
        draft_text = fixture.get("draft_text")
        if not draft_text:
            raise HTTPException(status_code=400, detail="Demo taslağı bulunamadı.")
        new_unverified: list[UnverifiedCitation] = []
    else:
        result = await db.execute(select(CaseSummary).where(CaseSummary.case_id == case_id))
        stored_summary = result.scalar_one_or_none()
        if stored_summary is None:
            raise HTTPException(status_code=400, detail="Dava özeti bulunamadı.")
        summary = CaseSummaryData.model_validate(stored_summary.summary_json)

        memo = ResearchMemo.model_validate(package.research_memo_json or {})
        strengths = StrengthsWeaknesses.model_validate(package.strengths_weaknesses_json or {})
        counter = CounterReport.model_validate(package.counter_arguments_json or {})
        core_articles, _ = await pipeline_service.retrieve_pipeline_articles(summary)

        draft_text, new_unverified = await pipeline_service.run_draft_stage(
            summary, case.represented_party, payload.draft_type,
            memo, strengths, counter, core_articles,
        )

    package.draft_text = draft_text
    existing_unverified = [
        u for u in package.unverified_citations_json or [] if u.get("stage") != "draft"
    ]
    package.unverified_citations_json = existing_unverified + [
        u.model_dump() for u in new_unverified
    ]
    await db.commit()
    await db.refresh(package)
    return package_to_schema(package)
