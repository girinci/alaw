"""PDF export for the preparation package and the rehearsal report.

Uses reportlab with the bundled DejaVu Sans font so Turkish characters
(ğ, ş, İ, ç, ö, ü) render correctly. Files are written under
backend/generated/ and served with FileResponse.
"""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from ..config import get_settings

FONTS_DIR = Path(__file__).resolve().parent.parent / "fonts"

NAVY = colors.HexColor("#0a1128")
GOLD = colors.HexColor("#a8861d")
CRIMSON = colors.HexColor("#7d1627")
GREY = colors.HexColor("#555555")

DISCLAIMER = (
    "ALaw bir hazırlık ve analiz aracıdır; hukuki tavsiye niteliği taşımaz. "
    "Nihai değerlendirme kullanıcının sorumluluğundadır."
)

_fonts_registered = False


def _register_fonts() -> None:
    global _fonts_registered
    if _fonts_registered:
        return
    pdfmetrics.registerFont(TTFont("DejaVuSans", str(FONTS_DIR / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", str(FONTS_DIR / "DejaVuSans-Bold.ttf")))
    _fonts_registered = True


def _styles() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle(
        "base", fontName="DejaVuSans", fontSize=9.5, leading=13.5, textColor=colors.black
    )
    return {
        "title": ParagraphStyle(
            "title", parent=base, fontName="DejaVuSans-Bold", fontSize=17, leading=22,
            textColor=NAVY, spaceAfter=2 * mm,
        ),
        "subtitle": ParagraphStyle(
            "subtitle", parent=base, fontSize=9, textColor=GREY, spaceAfter=4 * mm
        ),
        "h1": ParagraphStyle(
            "h1", parent=base, fontName="DejaVuSans-Bold", fontSize=12.5, leading=16,
            textColor=NAVY, spaceBefore=6 * mm, spaceAfter=2.5 * mm,
        ),
        "h2": ParagraphStyle(
            "h2", parent=base, fontName="DejaVuSans-Bold", fontSize=10.5, leading=14,
            textColor=GOLD, spaceBefore=3.5 * mm, spaceAfter=1.5 * mm,
        ),
        "body": ParagraphStyle("body", parent=base, spaceAfter=1.5 * mm),
        "small": ParagraphStyle("small", parent=base, fontSize=8, leading=11, textColor=GREY),
        "warning": ParagraphStyle(
            "warning", parent=base, fontSize=8.5, leading=12,
            textColor=colors.HexColor("#8a6d00"),
        ),
        "danger": ParagraphStyle("danger", parent=base, textColor=CRIMSON, spaceAfter=1.5 * mm),
    }


def _document(path: Path, title: str) -> SimpleDocTemplate:
    return SimpleDocTemplate(
        str(path),
        pagesize=A4,
        title=title,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )


def _escape(text: str) -> str:
    return (
        str(text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    )


def _article_label(article: dict | None) -> str:
    if not article:
        return ""
    label = f"[{article.get('kanun', '')} m.{article.get('madde_no', '')}]"
    if article.get("dogrulanamadi"):
        label += " (doğrulanamadı)"
    return label


def _rule() -> HRFlowable:
    return HRFlowable(width="100%", thickness=0.6, color=GOLD, spaceAfter=2 * mm)


def build_package_pdf(case, summary: dict, package) -> Path:
    """Render the preparation package as a professional PDF report."""
    _register_fonts()
    styles = _styles()
    output_dir = Path(get_settings().generated_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"paket_dosya_{case.id}.pdf"

    story = [
        Paragraph("ALaw — Hazırlık Paketi", styles["title"]),
        Paragraph(_escape(case.title), styles["subtitle"]),
        Paragraph(DISCLAIMER, styles["warning"]),
        _rule(),
    ]

    # --- case summary ---
    story.append(Paragraph("1. Dava Özeti", styles["h1"]))
    parties = summary.get("parties", {})
    story.append(
        Paragraph(
            f"<b>Davacı:</b> {_escape(parties.get('davaci'))} &nbsp;&nbsp; "
            f"<b>Davalı:</b> {_escape(parties.get('davali'))}",
            styles["body"],
        )
    )
    story.append(Paragraph(f"<b>Uyuşmazlık:</b> {_escape(summary.get('dispute_subject'))}", styles["body"]))
    if summary.get("claims"):
        story.append(Paragraph("Talepler", styles["h2"]))
        for claim in summary["claims"]:
            story.append(Paragraph(f"• {_escape(claim)}", styles["body"]))
    if summary.get("event_chronology"):
        story.append(Paragraph("Olay Kronolojisi", styles["h2"]))
        for item in summary["event_chronology"]:
            source = (
                f" <font size=7 color='#777777'>(pasaj #{item['source_passage_id']})</font>"
                if item.get("source_passage_id")
                else ""
            )
            story.append(
                Paragraph(
                    f"<b>{_escape(item.get('date') or '—')}</b> — {_escape(item.get('event'))}{source}",
                    styles["body"],
                )
            )
    if summary.get("key_evidence"):
        story.append(Paragraph("Kilit Deliller", styles["h2"]))
        for item in summary["key_evidence"]:
            source = (
                f" <font size=7 color='#777777'>(pasaj #{item['source_passage_id']})</font>"
                if item.get("source_passage_id")
                else ""
            )
            story.append(Paragraph(f"• {_escape(item.get('evidence'))}{source}", styles["body"]))

    # --- research memo ---
    memo = package.research_memo_json or {}
    if memo.get("memo_items"):
        story.append(Paragraph("2. Hukuki Araştırma Memosu", styles["h1"]))
        for item in memo["memo_items"]:
            flag = " (doğrulanamadı)" if item.get("dogrulanamadi") else ""
            story.append(
                Paragraph(
                    f"<b>{_escape(item.get('kanun'))} m.{_escape(item.get('madde_no'))}{flag}</b>",
                    styles["h2"],
                )
            )
            story.append(Paragraph(_escape(item.get("why_relevant")), styles["body"]))
            story.append(
                Paragraph(
                    f"<i>Somut bağlantı:</i> {_escape(item.get('connection_to_case'))}",
                    styles["body"],
                )
            )
            if item.get("related_passage_ids"):
                ids = ", ".join(f"#{i}" for i in item["related_passage_ids"])
                story.append(Paragraph(f"İlgili pasajlar: {ids}", styles["small"]))

    # --- strengths & weaknesses ---
    sw = package.strengths_weaknesses_json or {}
    if sw:
        story.append(Paragraph("3. Güçlü / Zayıf Yön Analizi", styles["h1"]))
        story.append(Paragraph("Güçlü Yönler", styles["h2"]))
        for item in sw.get("strengths", []):
            article = _article_label(item.get("supporting_article"))
            story.append(Paragraph(f"✓ {_escape(item.get('finding'))} {article}", styles["body"]))
        story.append(Paragraph("Zayıf Yönler", styles["h2"]))
        for item in sw.get("weaknesses", []):
            story.append(Paragraph(f"✗ {_escape(item.get('finding'))}", styles["danger"]))
            story.append(
                Paragraph(f"<i>Risk:</i> {_escape(item.get('risk_explanation'))}", styles["small"])
            )

    # --- counter arguments ---
    counter = package.counter_arguments_json or {}
    if counter:
        story.append(Paragraph("4. Karşı Argüman Raporu", styles["h1"]))
        for item in counter.get("counter_arguments", []):
            article = _article_label(item.get("supporting_article"))
            story.append(
                Paragraph(
                    f"⚔ <b>[Güç {item.get('strength_rating', '?')}/5]</b> "
                    f"{_escape(item.get('argument'))} {article}",
                    styles["body"],
                )
            )
            if item.get("suggested_response"):
                story.append(
                    Paragraph(
                        f"<i>Önerilen yanıt:</i> {_escape(item.get('suggested_response'))}",
                        styles["small"],
                    )
                )
        if counter.get("procedural_objections"):
            story.append(Paragraph("Usul İtirazları", styles["h2"]))
            for item in counter["procedural_objections"]:
                article = _article_label(item.get("supporting_article"))
                story.append(
                    Paragraph(
                        f"• <b>{_escape(item.get('objection_type'))}</b>: "
                        f"{_escape(item.get('explanation'))} {article}",
                        styles["body"],
                    )
                )
        if counter.get("missing_evidence_risks"):
            story.append(Paragraph("Eksik Delil Riskleri", styles["h2"]))
            for item in counter["missing_evidence_risks"]:
                story.append(
                    Paragraph(
                        f"• {_escape(item.get('risk'))} — {_escape(item.get('explanation'))}",
                        styles["body"],
                    )
                )

    # --- draft ---
    if package.draft_text:
        story.append(Paragraph("5. Taslak Belge", styles["h1"]))
        for paragraph_text in package.draft_text.split("\n"):
            if paragraph_text.strip():
                story.append(Paragraph(_escape(paragraph_text), styles["body"]))

    # --- unverified citations appendix ---
    unverified = package.unverified_citations_json or []
    if unverified:
        story.append(Paragraph("Ek: Doğrulanamayan Atıflar", styles["h1"]))
        for item in unverified:
            story.append(
                Paragraph(
                    f"⚠ [{_escape(item.get('stage'))}] {_escape(item.get('citation'))} — "
                    f"{_escape(item.get('context'))}",
                    styles["warning"],
                )
            )

    story.append(Spacer(1, 6 * mm))
    story.append(_rule())
    story.append(Paragraph(DISCLAIMER, styles["small"]))

    _document(path, f"ALaw Hazırlık Paketi — {case.title}").build(story)
    return path


def build_rehearsal_report_pdf(session, report: dict, case) -> Path:
    """Render the rehearsal report (+ transcript) as PDF."""
    _register_fonts()
    styles = _styles()
    output_dir = Path(get_settings().generated_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"prova_raporu_{session.id}.pdf"

    story = [
        Paragraph("ALaw — Prova Raporu", styles["title"]),
        Paragraph(
            f"{_escape(case.title)} · Oturum #{session.id} · "
            f"{session.started_at:%d.%m.%Y %H:%M}",
            styles["subtitle"],
        ),
        Paragraph(DISCLAIMER, styles["warning"]),
        _rule(),
        Paragraph(
            f"Genel Puan: <b>{report.get('overall_score', '?')}/5</b>", styles["h1"]
        ),
        Paragraph(_escape(report.get("overall_summary")), styles["body"]),
    ]

    strongest = report.get("strongest_answer")
    if strongest and strongest.get("answer_excerpt"):
        story.append(Paragraph("En Güçlü Yanıt", styles["h2"]))
        story.append(Paragraph(f"Soru: {_escape(strongest.get('question'))}", styles["small"]))
        story.append(Paragraph(f"“{_escape(strongest.get('answer_excerpt'))}”", styles["body"]))
        story.append(Paragraph(_escape(strongest.get("comment")), styles["small"]))
    weakest = report.get("weakest_answer")
    if weakest and weakest.get("answer_excerpt"):
        story.append(Paragraph("En Zayıf Yanıt", styles["h2"]))
        story.append(Paragraph(f"Soru: {_escape(weakest.get('question'))}", styles["small"]))
        story.append(Paragraph(f"“{_escape(weakest.get('answer_excerpt'))}”", styles["danger"]))
        story.append(Paragraph(_escape(weakest.get("comment")), styles["small"]))

    if report.get("counter_argument_performance"):
        story.append(Paragraph("Karşı Argüman Performansı", styles["h1"]))
        labels = {
            "iyi": "İyi savundu",
            "orta": "Orta",
            "zayif": "Zayıf kaldı",
            "ele_alinmadi": "Ele alınmadı",
        }
        for item in report["counter_argument_performance"]:
            story.append(
                Paragraph(
                    f"• <b>[{labels.get(item.get('handled'), item.get('handled'))}]</b> "
                    f"{_escape(item.get('argument'))} — {_escape(item.get('note'))}",
                    styles["body"],
                )
            )

    if report.get("recommended_articles"):
        story.append(Paragraph("Çalışılması Önerilen Maddeler", styles["h1"]))
        for item in report["recommended_articles"]:
            story.append(
                Paragraph(
                    f"• [{_escape(item.get('kanun'))} m.{_escape(item.get('madde_no'))}] "
                    f"{_escape(item.get('reason'))}",
                    styles["body"],
                )
            )

    if report.get("recommendations"):
        story.append(Paragraph("Duruşma Öncesi Öneriler", styles["h1"]))
        for index, recommendation in enumerate(report["recommendations"], start=1):
            story.append(Paragraph(f"{index}. {_escape(recommendation)}", styles["body"]))

    transcript = (session.transcript_json or {}).get("messages", [])
    if transcript:
        story.append(Paragraph("Tam Transkript", styles["h1"]))
        for message in transcript:
            speaker = "Karşı Taraf Vekili" if message.get("role") == "ai" else "Kullanıcı"
            evaluation = message.get("evaluation")
            score = (
                f" (değerlendirme: {evaluation['answer_strength']}/5)" if evaluation else ""
            )
            story.append(Paragraph(f"<b>{speaker}{score}:</b>", styles["h2"]))
            story.append(Paragraph(_escape(message.get("content")), styles["body"]))

    story.append(Spacer(1, 6 * mm))
    story.append(_rule())
    story.append(Paragraph(DISCLAIMER, styles["small"]))

    _document(path, f"ALaw Prova Raporu — {case.title}").build(story)
    return path
