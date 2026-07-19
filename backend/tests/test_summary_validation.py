"""Tests for summary passage_id validation (quality requirement 8f)."""

from app.services.summary_service import validate_summary

VALID_IDS = {1, 2, 3}

RAW_SUMMARY = {
    "parties": {"davaci": "Ahmet Yılmaz", "davali": "Örnek Tekstil A.Ş."},
    "dispute_subject": "İşçilik alacakları uyuşmazlığı.",
    "claims": ["Kıdem tazminatı talebi", ""],
    "case_type_prediction": "is_hukuku",
    "event_chronology": [
        {"date": "01.02.2020", "event": "İşe giriş", "source_passage_id": 1},
        {"date": "15.03.2024", "event": "İş akdinin feshi", "source_passage_id": 99},
        {"date": "", "event": "", "source_passage_id": 2},  # empty event -> dropped
    ],
    "key_evidence": [
        {"evidence": "İş sözleşmesi", "source_passage_id": "2"},
        {"evidence": "Tanık beyanı", "source_passage_id": None},
    ],
}


def test_valid_passage_ids_are_kept():
    summary = validate_summary(RAW_SUMMARY, VALID_IDS)
    assert summary.event_chronology[0].source_passage_id == 1
    # String ids are coerced to int
    assert summary.key_evidence[0].source_passage_id == 2


def test_unknown_passage_id_is_nulled_and_flagged():
    summary = validate_summary(RAW_SUMMARY, VALID_IDS)
    fesih = summary.event_chronology[1]
    assert fesih.source_passage_id is None
    assert any("id=99" in warning for warning in summary.validation_warnings)


def test_missing_source_is_allowed_without_warning():
    summary = validate_summary(RAW_SUMMARY, VALID_IDS)
    assert summary.key_evidence[1].source_passage_id is None
    assert len(summary.validation_warnings) == 1  # only the id=99 case


def test_empty_items_and_claims_are_dropped():
    summary = validate_summary(RAW_SUMMARY, VALID_IDS)
    assert len(summary.event_chronology) == 2
    assert summary.claims == ["Kıdem tazminatı talebi"]


def test_invalid_case_type_falls_back_to_diger():
    raw = dict(RAW_SUMMARY, case_type_prediction="ceza_hukuku")
    assert validate_summary(raw, VALID_IDS).case_type_prediction == "diger"
