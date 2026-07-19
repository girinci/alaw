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


# ---------- Preparation package (Module C stage outputs) ----------

class ArticleRef(BaseModel):
    """A legislation citation like [TBK m.112]."""

    kanun: str
    madde_no: str
    # Set by the citation verification layer when the article was not in
    # the RAG-retrieved list (hallucination safeguard)
    dogrulanamadi: bool = False


class MemoItem(BaseModel):
    kanun: str
    madde_no: str
    why_relevant: str
    connection_to_case: str
    related_passage_ids: list[int] = []
    dogrulanamadi: bool = False


class ResearchMemo(BaseModel):
    memo_items: list[MemoItem] = []


class StrengthItem(BaseModel):
    finding: str
    supporting_article: ArticleRef | None = None
    source_passage_ids: list[int] = []


class WeaknessItem(BaseModel):
    finding: str
    risk_explanation: str
    source_passage_ids: list[int] = []


class StrengthsWeaknesses(BaseModel):
    strengths: list[StrengthItem] = []
    weaknesses: list[WeaknessItem] = []


class CounterArgument(BaseModel):
    argument: str
    supporting_article: ArticleRef | None = None
    strength_rating: int = Field(ge=1, le=5, default=3)
    suggested_response: str = ""
    source_passage_ids: list[int] = []


class ProceduralObjection(BaseModel):
    # zamanasimi / gorev_itirazi / yetki_itirazi / husumet / arabuluculuk / diger
    objection_type: str
    explanation: str
    supporting_article: ArticleRef | None = None


class MissingEvidenceRisk(BaseModel):
    risk: str
    explanation: str


class CounterReport(BaseModel):
    counter_arguments: list[CounterArgument] = []
    procedural_objections: list[ProceduralObjection] = []
    missing_evidence_risks: list[MissingEvidenceRisk] = []


class UnverifiedCitation(BaseModel):
    stage: str  # memo / strengths_weaknesses / counter_arguments / draft
    citation_type: Literal["legislation", "passage"]
    citation: str
    context: str


class PrepPackageOut(BaseModel):
    id: int
    case_id: int
    research_memo: ResearchMemo | None = None
    strengths_weaknesses: StrengthsWeaknesses | None = None
    counter_arguments: CounterReport | None = None
    draft_text: str | None = None
    unverified_citations: list[UnverifiedCitation] = []
    created_at: datetime


class DraftRequest(BaseModel):
    draft_type: Literal["dilekce", "degerlendirme_notu"]


# ---------- Rehearsal mode (Module D) ----------

class AnswerEvaluation(BaseModel):
    """Structured evaluation produced after each user answer."""

    answer_strength: int = Field(ge=1, le=5)
    missed_points: list[str] = []
    suggested_articles: list[ArticleRef] = []
    better_response_hint: str = ""


class RehearsalAnswerIn(BaseModel):
    answer: str = Field(min_length=1, max_length=8000)


class TranscriptMessage(BaseModel):
    role: Literal["ai", "user"]
    content: str
    seed_id: int | None = None
    evaluation: AnswerEvaluation | None = None


class QuestionSeed(BaseModel):
    """One entry of the rehearsal question bank, built from the
    counter-argument report."""

    id: int
    kind: Literal["counter_argument", "procedural_objection", "missing_evidence"]
    text: str
    supporting_article: ArticleRef | None = None
    suggested_response: str = ""
    presses: int = 0
    covered: bool = False


class RehearsalSessionOut(BaseModel):
    id: int
    case_id: int
    started_at: datetime
    ended_at: datetime | None
    messages: list[TranscriptMessage] = []
    question_bank: list[QuestionSeed] = []
    has_report: bool = False


class CounterArgumentPerformance(BaseModel):
    seed_id: int | None = None
    argument: str
    handled: Literal["iyi", "orta", "zayif", "ele_alinmadi"] = "orta"
    note: str = ""


class AnswerHighlight(BaseModel):
    question: str = ""
    answer_excerpt: str = ""
    comment: str = ""


class RecommendedArticle(BaseModel):
    kanun: str
    madde_no: str
    reason: str = ""


class RehearsalReport(BaseModel):
    overall_summary: str
    overall_score: int = Field(ge=1, le=5, default=3)
    strongest_answer: AnswerHighlight | None = None
    weakest_answer: AnswerHighlight | None = None
    counter_argument_performance: list[CounterArgumentPerformance] = []
    recommended_articles: list[RecommendedArticle] = []
    recommendations: list[str] = []
