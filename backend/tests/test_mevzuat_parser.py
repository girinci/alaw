"""Tests for the legislation markdown parser (quality requirement 8b)."""

import pytest

from app.services.mevzuat_parser import MevzuatFormatError, parse_mevzuat_markdown

SAMPLE = """# TÜRK BORÇLAR KANUNU (6098)

> Not: bu satır editoryal bir nottur ve indekslenmemelidir.

## Madde 112
Borç hiç veya gereği gibi ifa edilmezse borçlu, kusursuzluğunu ispat etmedikçe
alacaklının zararını gidermekle yükümlüdür.

## Madde 146
Kanunda aksine bir hüküm bulunmadıkça, her alacak on yıllık zamanaşımına tabidir.
"""


def test_parses_statute_header():
    articles = parse_mevzuat_markdown(SAMPLE)
    assert articles[0].kanun_adi == "TÜRK BORÇLAR KANUNU"
    assert articles[0].kanun_no == "6098"


def test_parses_each_article_as_one_chunk():
    articles = parse_mevzuat_markdown(SAMPLE)
    assert [a.madde_no for a in articles] == ["112", "146"]
    # Multi-line article bodies are joined into one text
    assert "kusursuzluğunu ispat etmedikçe alacaklının" in articles[0].text


def test_editorial_notes_are_skipped():
    articles = parse_mevzuat_markdown(SAMPLE)
    assert all("editoryal" not in a.text for a in articles)


def test_missing_header_raises():
    with pytest.raises(MevzuatFormatError):
        parse_mevzuat_markdown("## Madde 1\nmetin")


def test_real_data_files_parse():
    """The shipped data/mevzuat files must parse into 40+ articles total."""
    from pathlib import Path

    from app.services.mevzuat_parser import parse_mevzuat_file

    mevzuat_dir = Path(__file__).resolve().parents[2] / "data" / "mevzuat"
    md_files = list(mevzuat_dir.glob("*.md"))
    assert md_files, "expected sample legislation files in data/mevzuat"
    total = sum(len(parse_mevzuat_file(f)) for f in md_files)
    assert total >= 40
