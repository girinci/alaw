"""Rehearsal engine tests: evaluation schema (quality req. 8g),
question bank construction and session flow decisions."""

import pytest
from pydantic import ValidationError

from app.schemas import AnswerEvaluation, CounterReport, RehearsalReport
from app.services.rehearsal_service import (
    MAX_PRESSES_PER_SEED,
    build_question_bank,
    decide_next_move,
    normalize_evaluation,
    normalize_report,
)

COUNTER_REPORT = CounterReport.model_validate(
    {
        "counter_arguments": [
            {
                "argument": "Fazla mesai iddiası tanıkla ispatlanamaz.",
                "strength_rating": 3,
                "suggested_response": "Puantaj kayıtları dosyadadır.",
            },
            {
                "argument": "Alacak zamanaşımına uğramıştır.",
                "supporting_article": {"kanun": "TBK", "madde_no": "147"},
                "strength_rating": 5,
                "suggested_response": "İhtarname zamanaşımını kesmiştir.",
            },
        ],
        "procedural_objections": [
            {"objection_type": "arabuluculuk", "explanation": "Dava şartı eksik olabilir."}
        ],
        "missing_evidence_risks": [
            {"risk": "Bordrolar sunulmadı.", "explanation": "Ücret ispatı zayıflar."}
        ],
    }
)


# ---- question bank ----

def test_bank_orders_counter_arguments_by_strength():
    bank = build_question_bank(COUNTER_REPORT)
    assert len(bank) == 4
    assert bank[0].text == "Alacak zamanaşımına uğramıştır."  # rating 5 first
    assert bank[0].kind == "counter_argument"
    assert bank[2].kind == "procedural_objection"
    assert bank[3].kind == "missing_evidence"
    assert [s.id for s in bank] == [1, 2, 3, 4]


# ---- press / pivot / close decisions ----

def test_weak_answer_presses_same_seed():
    bank = build_question_bank(COUNTER_REPORT)
    evaluation = AnswerEvaluation(answer_strength=1)
    move, seed = decide_next_move(bank[0], evaluation, bank)
    assert move == "press"
    assert seed is bank[0]
    assert not bank[0].covered


def test_press_limit_forces_pivot():
    bank = build_question_bank(COUNTER_REPORT)
    bank[0].presses = MAX_PRESSES_PER_SEED
    move, seed = decide_next_move(bank[0], AnswerEvaluation(answer_strength=1), bank)
    assert move == "pivot"
    assert bank[0].covered
    assert seed is bank[1]


def test_strong_answer_pivots_to_next_seed():
    bank = build_question_bank(COUNTER_REPORT)
    move, seed = decide_next_move(bank[0], AnswerEvaluation(answer_strength=4), bank)
    assert move == "pivot"
    assert seed is bank[1]


def test_exhausted_bank_closes_session():
    bank = build_question_bank(COUNTER_REPORT)
    for seed in bank[:-1]:
        seed.covered = True
    move, seed = decide_next_move(bank[-1], AnswerEvaluation(answer_strength=5), bank)
    assert move == "close"
    assert seed is None
    assert all(s.covered for s in bank)


# ---- evaluation schema (8g) ----

def test_evaluation_schema_bounds():
    with pytest.raises(ValidationError):
        AnswerEvaluation(answer_strength=0)
    with pytest.raises(ValidationError):
        AnswerEvaluation(answer_strength=6)


def test_normalize_evaluation_repairs_sloppy_output():
    raw = {
        "answer_strength": "7",  # clamped
        "missed_points": ["Zamanaşımının kesildiği tarih söylenmedi", ""],
        "suggested_articles": [
            {"kanun": "TBK", "madde_no": "154"},
            {"kanun": "eksik"},  # no madde_no -> dropped
        ],
        "better_response_hint": None,
    }
    evaluation = normalize_evaluation(raw)
    assert evaluation.answer_strength == 5
    assert evaluation.missed_points == ["Zamanaşımının kesildiği tarih söylenmedi"]
    assert len(evaluation.suggested_articles) == 1
    assert evaluation.better_response_hint == ""


# ---- report normalization ----

def test_normalize_report_validates_and_filters():
    bank = build_question_bank(COUNTER_REPORT)
    raw = {
        "overall_summary": "Genel olarak hazır.",
        "overall_score": 4,
        "strongest_answer": {"question": "Q", "answer_excerpt": "A", "comment": "C"},
        "counter_argument_performance": [
            {"seed_id": 1, "argument": "Zamanaşımı", "handled": "iyi", "note": ""},
            {"seed_id": 99, "argument": "Bilinmeyen", "handled": "acayip", "note": ""},
        ],
        "recommended_articles": [{"kanun": "TBK", "madde_no": "147", "reason": "..."}],
        "recommendations": ["İhtarname tarihini ezberleyin."],
    }
    report = normalize_report(raw, bank)
    assert isinstance(report, RehearsalReport)
    assert report.overall_score == 4
    # Unknown seed_id nulled, invalid handled value coerced
    assert report.counter_argument_performance[1].seed_id is None
    assert report.counter_argument_performance[1].handled == "orta"
    assert report.recommended_articles[0].madde_no == "147"
