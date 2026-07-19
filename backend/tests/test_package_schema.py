"""Package JSON schema validation tests (quality requirement 8d)."""

import pytest
from pydantic import ValidationError

from app.schemas import (
    CounterArgument,
    CounterReport,
    PrepPackageOut,
    ResearchMemo,
    StrengthsWeaknesses,
)

MEMO = {
    "memo_items": [
        {
            "kanun": "TBK",
            "madde_no": "112",
            "why_relevant": "Sözleşmeye aykırılık iddiasının dayanağı.",
            "connection_to_case": "Davacının tazminat talebi bu maddeye dayanıyor.",
            "related_passage_ids": [1, 2],
        }
    ]
}

STRENGTHS = {
    "strengths": [
        {
            "finding": "Yazılı iş sözleşmesi mevcut.",
            "supporting_article": {"kanun": "İş Kanunu", "madde_no": "8"},
            "source_passage_ids": [3],
        }
    ],
    "weaknesses": [
        {
            "finding": "Fazla mesai kayıtları eksik.",
            "risk_explanation": "İspat yükü açısından risk oluşturur.",
            "source_passage_ids": [],
        }
    ],
}

COUNTER = {
    "counter_arguments": [
        {
            "argument": "Alacak zamanaşımına uğramıştır.",
            "supporting_article": {"kanun": "TBK", "madde_no": "146"},
            "strength_rating": 4,
            "suggested_response": "Zamanaşımının kesildiği ihtarname ile ispatlanabilir.",
            "source_passage_ids": [5],
        }
    ],
    "procedural_objections": [
        {"objection_type": "zamanasimi", "explanation": "5 yıllık süre dolmuş olabilir."}
    ],
    "missing_evidence_risks": [
        {"risk": "Tanık listesi sunulmamış.", "explanation": "Fazla mesai ispatı zorlaşır."}
    ],
}


def test_full_package_validates():
    package = PrepPackageOut(
        id=1,
        case_id=1,
        research_memo=ResearchMemo.model_validate(MEMO),
        strengths_weaknesses=StrengthsWeaknesses.model_validate(STRENGTHS),
        counter_arguments=CounterReport.model_validate(COUNTER),
        created_at="2026-01-01T00:00:00Z",
    )
    assert package.research_memo.memo_items[0].madde_no == "112"
    assert package.counter_arguments.counter_arguments[0].strength_rating == 4
    # Unset flags default to verified / empty
    assert package.research_memo.memo_items[0].dogrulanamadi is False
    assert package.unverified_citations == []


def test_strength_rating_bounds_are_enforced():
    with pytest.raises(ValidationError):
        CounterArgument(argument="x", strength_rating=6)
    with pytest.raises(ValidationError):
        CounterArgument(argument="x", strength_rating=0)


def test_partial_package_is_valid():
    """Stages fill in progressively; missing stages must be allowed."""
    package = PrepPackageOut(id=1, case_id=1, created_at="2026-01-01T00:00:00Z")
    assert package.research_memo is None
    assert package.draft_text is None


def test_counter_report_defaults_to_empty_lists():
    report = CounterReport.model_validate({})
    assert report.counter_arguments == []
    assert report.procedural_objections == []
    assert report.missing_evidence_risks == []
