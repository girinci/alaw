"""Generate the fictional sample case PDFs in examples/.

Creates three documents for a fictional işçi alacağı (employee
receivables) case so the full end-to-end flow — upload, summary,
pipeline, rehearsal — can be demonstrated:

    examples/dava_dilekcesi.pdf
    examples/cevap_dilekcesi.pdf
    examples/is_sozlesmesi.pdf

All names, parties and facts are fictional. Run from the repo root:
    python scripts/generate_sample_pdfs.py
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer  # noqa: E402

FONTS_DIR = REPO_ROOT / "backend" / "app" / "fonts"
EXAMPLES_DIR = REPO_ROOT / "examples"

pdfmetrics.registerFont(TTFont("DejaVuSans", str(FONTS_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", str(FONTS_DIR / "DejaVuSans-Bold.ttf")))

BODY = ParagraphStyle("body", fontName="DejaVuSans", fontSize=10, leading=15, spaceAfter=3 * mm)
HEAD = ParagraphStyle(
    "head", parent=BODY, fontName="DejaVuSans-Bold", fontSize=12, spaceAfter=5 * mm, alignment=1
)
SUB = ParagraphStyle("sub", parent=BODY, fontName="DejaVuSans-Bold", spaceBefore=3 * mm)

DAVA_DILEKCESI = [
    ("h", "İSTANBUL ANADOLU NÖBETÇİ İŞ MAHKEMESİ'NE"),
    ("s", "DAVACI:"),
    ("p", "Mehmet Demir (T.C. 11111111111) — Örnek Mah. Deneme Sok. No:5 Kadıköy/İstanbul"),
    ("s", "DAVALI:"),
    ("p", "Yıldız Tekstil San. ve Tic. A.Ş. — Sanayi Mah. Üretim Cad. No:12 Tuzla/İstanbul"),
    ("s", "KONU:"),
    ("p", "Fazlaya ilişkin haklarımız saklı kalmak kaydıyla; 85.000 TL kıdem tazminatı, "
          "25.000 TL ihbar tazminatı, 40.000 TL fazla mesai ücreti ve 12.000 TL yıllık izin "
          "ücreti alacaklarının faiziyle birlikte davalıdan tahsili talebidir."),
    ("s", "AÇIKLAMALAR:"),
    ("p", "1. Müvekkil Mehmet Demir, 01.03.2019 tarihinde davalı şirkette satış temsilcisi "
          "olarak çalışmaya başlamış; iş sözleşmesi 15.01.2024 tarihinde işveren tarafından "
          "feshedilmiştir. Son brüt ücreti 32.000 TL'dir."),
    ("p", "2. Fesih, 'performans düşüklüğü' gerekçesine dayandırılmış; ancak müvekkilin yazılı "
          "savunması alınmamış, fesih bildirimi de somut bir sebep içermemiştir. Fesih usulüne "
          "aykırıdır (İş Kanunu m.19)."),
    ("p", "3. Müvekkil, çalışma süresi boyunca hafta içi ortalama 09.00-20.00 saatleri arasında "
          "çalışmış, haftalık 45 saati aşan yaklaşık 9 saatlik fazla çalışma ücreti "
          "ödenmemiştir. Tanık beyanları ve işyeri giriş-çıkış kayıtları ile ispatlanacaktır."),
    ("p", "4. Müvekkilin kullandırılmayan 14 gün yıllık izni bulunmaktadır. 21.02.2024 tarihinde "
          "arabuluculuk başvurusu yapılmış, 11.03.2024 tarihli son tutanak ile anlaşmama ile "
          "sonuçlanmıştır."),
    ("s", "HUKUKİ NEDENLER:"),
    ("p", "4857 sayılı İş Kanunu, 1475 sayılı Kanun m.14, 6098 sayılı TBK ve ilgili mevzuat."),
    ("s", "HUKUKİ DELİLLER:"),
    ("p", "İş sözleşmesi, ücret bordroları, işyeri giriş-çıkış kayıtları, tanık beyanları, "
          "arabuluculuk son tutanağı, bilirkişi incelemesi."),
    ("s", "SONUÇ VE İSTEM:"),
    ("p", "Yukarıda açıklanan nedenlerle; toplam 162.000 TL alacağın en yüksek banka mevduat "
          "faizi ile birlikte davalıdan tahsiline, yargılama giderleri ile vekâlet ücretinin "
          "davalıya yükletilmesine karar verilmesini saygıyla arz ve talep ederiz. 25.03.2024"),
    ("p", "Davacı Vekili — Av. Ayşe Kaya"),
]

CEVAP_DILEKCESI = [
    ("h", "İSTANBUL ANADOLU 5. İŞ MAHKEMESİ'NE"),
    ("s", "DOSYA NO:"),
    ("p", "2024/456 E."),
    ("s", "CEVAP VEREN (DAVALI):"),
    ("p", "Yıldız Tekstil San. ve Tic. A.Ş."),
    ("s", "AÇIKLAMALAR:"),
    ("p", "1. Davacının iş sözleşmesi, satış hedeflerinin üst üste üç dönem boyunca tutturulamaması "
          "ve 08-09 Ocak 2024 tarihlerinde mazeretsiz devamsızlık yapması nedeniyle geçerli "
          "nedenle feshedilmiştir. Fesih öncesinde davacıya 05.12.2023 tarihli yazılı ihtar "
          "verilmiştir."),
    ("p", "2. Fazla mesai iddiaları gerçeği yansıtmamaktadır. İş sözleşmesinin 7. maddesi uyarınca "
          "yıllık 270 saate kadar fazla çalışma ücreti aylık ücrete dahildir. Ayrıca davacının "
          "fazla mesai alacağı iddialarının beş yıllık zamanaşımına uğrayan kısmı için "
          "zamanaşımı def'ini ileri sürüyoruz (İş Kanunu m.32, TBK m.147)."),
    ("p", "3. Davacıya 2023 yılı içerisinde 10 gün yıllık izin kullandırılmış olup izin "
          "defterinde imzası mevcuttur. Kalan izin alacağı hesabı hatalıdır."),
    ("p", "4. Kıdem tazminatı hesabında esas alınan ücret, yan haklar eklenerek şişirilmiştir; "
          "giydirilmiş ücret hesabına itiraz ederiz. Bilirkişi incelemesi talep olunur."),
    ("s", "SONUÇ VE İSTEM:"),
    ("p", "Haksız ve hukuki dayanaktan yoksun davanın reddine, yargılama giderleri ile vekâlet "
          "ücretinin davacıya yükletilmesine karar verilmesini saygıyla arz ve talep ederiz. "
          "18.04.2024"),
    ("p", "Davalı Vekili — Av. Can Öztürk"),
]

IS_SOZLESMESI = [
    ("h", "BELİRSİZ SÜRELİ İŞ SÖZLEŞMESİ"),
    ("s", "TARAFLAR:"),
    ("p", "İşveren: Yıldız Tekstil San. ve Tic. A.Ş. (Tuzla/İstanbul) — İşçi: Mehmet Demir "
          "(Kadıköy/İstanbul). İşbu sözleşme 01.03.2019 tarihinde imzalanmıştır."),
    ("s", "MADDE 3 — GÖREV TANIMI:"),
    ("p", "İşçi, satış temsilcisi unvanıyla; müşteri portföyünün yönetimi, sipariş takibi ve "
          "aylık satış hedeflerinin gerçekleştirilmesi işlerini üstlenir."),
    ("s", "MADDE 5 — ÜCRET:"),
    ("p", "İşçiye aylık brüt 8.500 TL ücret ödenir. Ücret her ayın son iş günü banka hesabına "
          "yatırılır. Satış primleri üç ayda bir hesaplanır."),
    ("s", "MADDE 6 — ÇALIŞMA SÜRESİ:"),
    ("p", "Haftalık çalışma süresi 45 saattir; çalışma günleri Pazartesi-Cumartesi olup günlük "
          "çalışma saatleri 09.00-18.00 arasındadır."),
    ("s", "MADDE 7 — FAZLA ÇALIŞMA:"),
    ("p", "İşçi, işverenin talebi hâlinde fazla çalışma yapmayı kabul eder. Yıllık 270 saate "
          "kadar fazla çalışma ücreti aylık ücrete dahildir."),
    ("s", "MADDE 9 — SÖZLEŞMENİN FESHİ:"),
    ("p", "Taraflar, 4857 sayılı İş Kanunu'nun bildirim sürelerine ilişkin hükümlerine uymak "
          "kaydıyla sözleşmeyi feshedebilir. İşçinin ahlak ve iyi niyet kurallarına aykırı "
          "davranışı hâlinde işveren, sözleşmeyi bildirimsiz feshedebilir."),
    ("p", "İşbu sözleşme iki nüsha düzenlenerek taraflarca okunup imzalanmıştır. 01.03.2019"),
]


def build_pdf(filename: str, blocks: list[tuple[str, str]]) -> None:
    path = EXAMPLES_DIR / filename
    styles = {"h": HEAD, "s": SUB, "p": BODY}
    story = []
    for kind, text in blocks:
        story.append(Paragraph(text, styles[kind]))
        if kind == "h":
            story.append(Spacer(1, 2 * mm))
    SimpleDocTemplate(
        str(path), pagesize=A4, topMargin=22 * mm, bottomMargin=22 * mm,
        leftMargin=22 * mm, rightMargin=22 * mm, title=filename,
    ).build(story)
    print(f"  wrote {path}")


def main() -> None:
    EXAMPLES_DIR.mkdir(exist_ok=True)
    build_pdf("dava_dilekcesi.pdf", DAVA_DILEKCESI)
    build_pdf("cevap_dilekcesi.pdf", CEVAP_DILEKCESI)
    build_pdf("is_sozlesmesi.pdf", IS_SOZLESMESI)


if __name__ == "__main__":
    main()
