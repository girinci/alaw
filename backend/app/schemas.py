"""Pydantic request/response schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CaseType = Literal["is_hukuku", "borclar", "tuketici", "kira", "aile", "diger"]
RepresentedParty = Literal["davaci", "davali", "unknown"]
DocumentType = Literal[
    "dilekce",
    "cevap_dilekcesi",
    "sozlesme",
    "delil",
    "bilirkisi_raporu",
    "tanik_beyani",
    "diger",
]


# ---------- Case ----------

class CaseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    represented_party: RepresentedParty = "unknown"


class CaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    case_type: str | None
    represented_party: str
    status: str
    created_at: datetime


class CaseDetailOut(CaseOut):
    documents: list["DocumentOut"] = []


# ---------- Document ----------

class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    case_id: int
    file_name: str
    document_type: str
    page_count: int
    created_at: datetime


class UploadResultOut(BaseModel):
    documents: list[DocumentOut]
    passage_count: int


# ---------- Passage ----------

class PassageOut(BaseModel):
    id: int
    document_id: int
    file_name: str
    page_number: int
    passage_index: int
    text: str


# ---------- Case summary (LLM output schema, section 6/A) ----------

class ChronologyItem(BaseModel):
    date: str
    event: str
    source_passage_id: int | None = None


class EvidenceItem(BaseModel):
    evidence: str
    source_passage_id: int | None = None


class Parties(BaseModel):
    davaci: str = ""
    davali: str = ""


class CaseSummaryData(BaseModel):
    parties: Parties = Parties()
    dispute_subject: str = ""
    claims: list[str] = []
    case_type_prediction: CaseType = "diger"
    event_chronology: list[ChronologyItem] = []
    key_evidence: list[EvidenceItem] = []
    # Items whose passage_id failed backend validation (hallucination safeguard)
    validation_warnings: list[str] = []


class CaseSummaryOut(BaseModel):
    case_id: int
    summary: CaseSummaryData
    approved: bool


class CaseSummaryUpdate(BaseModel):
    summary: CaseSummaryData
    approved: bool = False
