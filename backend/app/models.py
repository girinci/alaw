"""SQLAlchemy ORM models.

The Passage table is the foundation of the document-citation system:
every uploaded document is stored passage by passage so that each LLM
finding can link back to a concrete passage_id.
"""

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    case_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # Perspective for all analysis: davaci / davali / unknown
    represented_party: Mapped[str] = mapped_column(String(20), default="unknown")
    # uploaded -> summary_review -> analysis -> completed
    status: Mapped[str] = mapped_column(String(30), default="uploaded")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    documents: Mapped[list["Document"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    summary: Mapped["CaseSummary | None"] = relationship(
        back_populates="case", cascade="all, delete-orphan", uselist=False
    )
    prep_packages: Mapped[list["PrepPackage"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    rehearsal_sessions: Mapped[list["RehearsalSession"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"))
    file_name: Mapped[str] = mapped_column(String(255))
    # dilekce / cevap_dilekcesi / sozlesme / delil / bilirkisi_raporu / tanik_beyani / diger
    document_type: Mapped[str] = mapped_column(String(30), default="diger")
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    case: Mapped["Case"] = relationship(back_populates="documents")
    passages: Mapped[list["Passage"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class Passage(Base):
    __tablename__ = "passages"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    page_number: Mapped[int] = mapped_column(Integer)
    passage_index: Mapped[int] = mapped_column(Integer)  # order within the document
    text: Mapped[str] = mapped_column(Text)

    document: Mapped["Document"] = relationship(back_populates="passages")


class CaseSummary(Base):
    __tablename__ = "case_summaries"

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), unique=True)
    summary_json: Mapped[dict] = mapped_column(JSON)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)

    case: Mapped["Case"] = relationship(back_populates="summary")


class PrepPackage(Base):
    __tablename__ = "prep_packages"

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"))
    research_memo_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    strengths_weaknesses_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    counter_arguments_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    draft_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    unverified_citations_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    pdf_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    case: Mapped["Case"] = relationship(back_populates="prep_packages")


class RehearsalSession(Base):
    __tablename__ = "rehearsal_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    transcript_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    evaluation_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    case: Mapped["Case"] = relationship(back_populates="rehearsal_sessions")
