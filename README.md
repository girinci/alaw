# ALaw — AI Destekli Hukuki Dosya Hazırlık ve Prova Asistanı

> **EN:** ALaw is an AI-powered case-file preparation, analysis and courtroom-rehearsal assistant for legal professionals working with Turkish law — every AI finding is linked to a verifiable source.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-async-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-Vite%20%2B%20Tailwind-61DAFB?logo=react&logoColor=black)
![Claude](https://img.shields.io/badge/Claude-API-D97757?logo=anthropic&logoColor=white)
![ChromaDB](https://img.shields.io/badge/RAG-ChromaDB-5A4FCF)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

> ⚖️ **ALaw bir hazırlık ve analiz aracıdır; hukuki tavsiye niteliği taşımaz. Nihai değerlendirme kullanıcının sorumluluğundadır.**

---

## Motivasyon

Hukukçular her dosya için saatlerini belge okumaya, mevzuat taramaya ve duruşma öncesi "karşı taraf ne soracak?" egzersizine harcar. ABD'de bu kategori kanıtlandı: **Learned Hand** mahkemelere, **Harvey** avukatlara yapay zekâ destekli hazırlık sunuyor — ikisinin de ortak felsefesi *yapay zekâ karar vermez, hazırlığı hızlandırır*. ALaw aynı felsefeyi ("**AI hazırlar, insan karar verir**") Türk hukukuna uyarlar ve ana akım ürünlerde bulunmayan özgün bir modül ekler: yapay zekânın **karşı taraf vekili** rolüne girdiği interaktif **Prova Modu**.

## Demo

<!-- docs/demo.gif: tam akış — yükleme → özet onayı → pipeline → paket → prova (ekran kaydından üretin) -->
![Demo](docs/demo.gif)

| | |
|---|---|
| ![Yeni dosya](docs/screenshots/new-case.png) <!-- Yeni Dosya sayfası: sürükle-bırak + tür etiketleri --> | ![Hazırlık ekranı](docs/screenshots/preparation.png) <!-- SSE canlı pipeline ilerlemesi --> |
| ![Paket sayfası](docs/screenshots/package-citation.png) <!-- Paket sayfası, sağda pasaj atıf paneli AÇIK hâlde --> | ![Prova sohbeti](docs/screenshots/rehearsal.png) <!-- Mahkeme salonu tarzı prova, soru bankası sidebar'ı --> |

> 💡 **API anahtarı olmadan denemek için:** `backend/.env` içinde `DEMO_MODE=true` yapın. Uygulama, `examples/demo_package/` altındaki önceden üretilmiş kurgusal işçi alacağı dosyasını LLM çağrısı yapmadan servis eder; SSE pipeline animasyonu ve 3-4 turluk senaryolu prova akışı aynen çalışır.

## Özellikler

- 📎 **Pasaj düzeyinde atıf sistemi** — her bulgu `[dosya.pdf, s.2]` biçiminde kaynağına bağlanır; tıklayınca tam pasaj yan panelde açılır, mevzuat atıflarında hover ile madde metni görünür
- 🛡️ **Halüsinasyon önlemi** — RAG ile getirilmemiş madde veya bu dosyaya ait olmayan pasaj atıfları backend'de yakalanır, **"doğrulanamadı"** sarı rozetiyle işaretlenir ve pakette ayrıca listelenir
- ⚔️ **Prova Modu (özgün modül)** — karşı argüman raporundan üretilen soru bankasıyla yapay zekâ karşı taraf vekili rolünde sizi sınar: zayıf yanıtta bastırır, güçlü yanıtta yeni saldırı hattına geçer; oturum sonunda madde önerili performans raporu üretir
- 🧠 **Map-reduce dava özeti** — tüm pasajlar gruplar hâlinde işlenir, hiçbir bilgi tek prompt'a sığdırılmaya çalışılmaz; özet insan onayından geçmeden analiz başlamaz
- 📚 **Türk mevzuatına özel RAG** — madde-başına-chunk indeksleme, dava türüne göre kanun filtresi, çok sorgulu retrieval
- 🔄 **Dört aşamalı pipeline + SSE** — araştırma memosu → güçlü/zayıf analiz → karşı argümanlar → taslak; ilerleme canlı yayınlanır
- 📄 **PDF dışa aktarma** — hazırlık paketi ve prova raporu, Türkçe karakter destekli kurumsal PDF olarak indirilebilir

## Mimari

```mermaid
flowchart LR
    subgraph Frontend["React + Vite + Tailwind"]
        UI[Türkçe UI\nAtıf paneli · Prova sohbeti]
    end
    subgraph Backend["FastAPI (async)"]
        API[REST + SSE]
        PIPE[Hazırlık Pipeline'ı]
        REH[Prova Motoru]
        VER[Atıf Doğrulama Katmanı]
    end
    subgraph Storage
        DB[(SQLite\ndava/belge/pasaj)]
        VDB[(ChromaDB\ndocuments + mevzuat)]
    end
    LLM[Claude API\nservices/llm_service.py]

    UI <--> API
    API --> PIPE --> VER
    API --> REH
    PIPE <--> VDB
    PIPE <--> DB
    REH <--> DB
    PIPE <--> LLM
    REH <--> LLM
```

**Dört aşamalı pipeline:**

```mermaid
flowchart LR
    S[Onaylı Özet] --> A1[1. Araştırma Memosu]
    A1 --> A2[2. Güçlü / Zayıf]
    A2 --> A3[3. Karşı Argümanlar]
    A3 --> A4[4. Taslak - isteğe bağlı]
    A3 --> P[Prova Modu\nsoru bankası]
    R[(RAG: aşamaya özel\n10-15 pasaj + maddeler)] -.-> A1 & A2 & A3
```

**Atıf doğrulama akışı:**

```mermaid
flowchart LR
    LLMOUT[LLM çıktısı] --> C1{Madde RAG\nlistesinde mi?}
    LLMOUT --> C2{passage_id bu\ndosyaya mı ait?}
    C1 -- hayır --> F[⚠ doğrulanamadı rozeti\n+ unverified_citations]
    C2 -- hayır --> F
    C1 -- evet --> OK[✓ tıklanabilir atıf]
    C2 -- evet --> OK
```

**Prova döngüsü:**

```mermaid
flowchart LR
    B[Soru bankası\nkarşı argüman raporundan] --> Q[Vekil sorusu]
    Q --> U[Kullanıcı yanıtı]
    U --> E[Değerlendirme 1-5]
    E -- zayıf --> Q2[Aynı noktaya bastır] --> U
    E -- güçlü --> N[Sonraki argümana geç] --> Q
    N -- banka bitti --> RPT[Prova Raporu + PDF]
```

Detaylı gerekçeler için: [docs/architecture.md](docs/architecture.md)

## Teknoloji Yığını

| Katman | Teknoloji |
|---|---|
| Backend | Python 3.11+, FastAPI (async), SQLAlchemy 2 + SQLite |
| LLM | Anthropic Claude API (`claude-sonnet-4-6`), tek geçit: `services/llm_service.py` |
| RAG | ChromaDB (kalıcı, yerel) + sentence-transformers `paraphrase-multilingual-mpnet-base-v2` |
| PDF okuma | pypdf + pytesseract/pypdfium2 OCR fallback (taranmış sayfalar) |
| PDF üretme | reportlab + gömülü DejaVu Sans (Türkçe karakter desteği) |
| Frontend | React 18, Vite, TailwindCSS v4, react-router |
| Akış | SSE (sse-starlette) — fetch-streaming ile tüketilir |
| Test | pytest (41 test) |

## Kurulum

**1. Backend**

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env   # macOS/Linux: cp .env.example .env
# .env dosyasına ANTHROPIC_API_KEY değerinizi yazın (veya DEMO_MODE=true yapın)
uvicorn app.main:app --port 8000 --reload
```

**2. Mevzuat indeksi** (ilk çalıştırmada embedding modeli indirilir, birkaç dakika sürebilir)

```bash
# repo kökünden, backend venv'i aktifken
python scripts/ingest_mevzuat.py
```

**3. Frontend**

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173
```

**4. (İsteğe bağlı) Örnek PDF'leri yeniden üretmek**

```bash
python scripts/generate_sample_pdfs.py
```

> 📌 `data/mevzuat/` altındaki madde metinleri demo amaçlı özetlerdir. Güncel ve tam metinleri [mevzuat.gov.tr](https://www.mevzuat.gov.tr) adresinden indirip aynı `# KANUN ADI (No)` / `## Madde X` formatında ekleyin ve ingest script'ini yeniden çalıştırın — indeksleme idempotenttir.

## Örnek Kullanım (uçtan uca)

1. **Yeni Dosya** → başlık girin, **Davacı** tarafını seçin.
2. `examples/` içindeki üç kurgusal PDF'i sürükleyin: `dava_dilekcesi.pdf` (Dava Dilekçesi), `cevap_dilekcesi.pdf` (Cevap Dilekçesi), `is_sozlesmesi.pdf` (Sözleşme) → **Özeti Çıkar**.
3. **Özet İncelemesi**: kronolojiyi ve delilleri kaynak atıflarıyla kontrol edin, gerekiyorsa düzeltin → **Onayla ve Analize Başla**.
4. **Hazırlık Ekranı**: beş adımlı pipeline'ı canlı izleyin; tamamlanan aşamalar panel olarak açılır.
5. **Paket Sayfası**: sekmelerde gezinin; `[İş Kanunu m.41]` üzerine gelin (madde metni popover'ı), pasaj atıfına tıklayın (kaynak paneli). `HMK m.107` atıfındaki sarı **doğrulanamadı** rozetine dikkat — halüsinasyon önleminin canlı örneği.
6. **Provayı Başlat**: karşı taraf vekili sözleşmedeki 270 saat klozuyla açılış yapacaktır. Birkaç tur yanıt verin; zayıf yanıtta bastırdığını, güçlü yanıtta konu değiştirdiğini gözlemleyin.
7. **Provayı Bitir** → performans raporunu inceleyin, **Raporu PDF İndir**.

## Etik ve Sınırlılıklar

- **Karar değil, hazırlık:** ALaw kasıtlı olarak "dava kazanır mısınız?" sorusuna cevap üretmez; güçlü/zayıf yön ve risk sunar. Karar ve sorumluluk hukukçudadır — her sayfada sabit uyarı çubuğu bulunur.
- **Doğrulanabilirlik önce gelir:** Atıfsız bulgu üretimi tasarım gereği engellenir; doğrulanamayan atıflar gizlenmez, açıkça işaretlenir.
- **İnsan onayı şarttır:** Analiz, kullanıcı özeti onaylamadan başlamaz; taslaklar "yapay zekâ taslağıdır" şerhiyle açılır.
- **Sınırlar:** Mevzuat kapsamı eklenen dosyalarla sınırlıdır; içtihat (Yargıtay) araması henüz yoktur; LLM çıktısı hukuki doğruluk garantisi taşımaz. Üretilen hiçbir metin hukuki tavsiye değildir.

## Yol Haritası

- [ ] Belgeler arası tutarlılık denetçisi (dilekçe ile deliller arasındaki çelişkilerin tespiti)
- [ ] Yargıtay içtihat koleksiyonu (ayrı RAG collection + emsal karar atıfları)
- [ ] Çoklu dosya karşılaştırma (benzer davalar arasında strateji kıyası)
- [ ] Docker Compose ile tek komut kurulum
- [ ] Kullanıcı hesapları ve dosya paylaşımı

## Lisans

[MIT](LICENSE) © 2026
