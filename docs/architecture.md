# ALaw — Mimari Kararlar

> Bu belge, projedeki temel mimari tercihlerin gerekçelerini mülakat hazırlığı
> formatında ("neden böyle?") açıklar.
>
> This project is inspired by judicial-support platforms such as **Learned
> Hand** and lawyer-facing tools such as **Harvey**: *the AI prepares, the
> human decides.* ALaw adapts this proven category to Turkish law and adds an
> interactive rehearsal module.

## 1. Neden RAG (ve neden iki ayrı collection)?

LLM'lerin Türk mevzuatı hakkındaki parametrik bilgisi güncel değildir ve
madde numarası düzeyinde güvenilmezdir — tam da halüsinasyonun en tehlikeli
olduğu yer. Bu yüzden model mevzuatı "hatırlamaz"; **ChromaDB'deki `mevzuat`
collection'ından getirilen maddeler dışında atıf yapması yasaktır** ve bu
kural doğrulama katmanıyla zorlanır. Belgeler için ayrı `documents`
collection'ı tutulur çünkü iki korpusun yaşam döngüsü farklıdır: mevzuat
global ve kalıcıdır, belge pasajları dava-bazlıdır (metadata `case_id`
filtresiyle izole edilir ve dava silinince temizlenir).

Mevzuatta chunk birimi **tek maddedir**. Hukuki atıfın doğal birimi madde
olduğu için ([TBK m.112]) daha küçük parçalamak atıf bütünlüğünü bozar,
daha büyük parçalamak retrieval isabetini düşürür.

## 2. Neden çok aşamalı pipeline (tek dev prompt değil)?

Tek çağrıda "özet + memo + analiz + karşı argüman" istemek üç soruna yol
açar: (a) çıktı şeması kontrol edilemez, (b) uzun bağlamda "lost in the
middle" ile kritik pasajlar atlanır, (c) hata tek noktada tüm paketi
çökertir. Dört aşamalı pipeline'da her aşamanın kendi prompt dosyası, kendi
JSON şeması ve kendi doğrulaması vardır; aşamalar birbirinin **doğrulanmış**
çıktısını girdi alır (memo → güçlü/zayıf → karşı argüman → taslak). Bu aynı
zamanda SSE ile aşama aşama ilerleme göstermeyi ve hatada yalnızca ilgili
aşamayı yeniden çalıştırmayı mümkün kılar.

## 3. Neden pasaj düzeyinde atıf?

"Kaynağa bağla" ilkesi cümle değil **pasaj** granülaritesinde uygulanır:
her belge ~600 token'lık, sayfa sınırını aşmayan pasajlara bölünür ve her
pasaj DB'de kimlikli bir satırdır (`Passage.id`). LLM'e verilen her pasaj
`passage_id` etiketi taşır ve model bulgularını bu id'lerle işaretlemek
zorundadır. Böylece:

- UI'da her bulgu tek tıkla **tam kaynak bağlamına** (dosya adı + sayfa +
  metin) açılır — Learned Hand'in "verifiable AI" yaklaşımının uyarlaması;
- doğrulama mekanikleşir: dönen id **bu davaya ait değilse** bulgu
  "kaynaksız" olarak işaretlenir (halüsinasyon önlemi arka planda string
  benzerliği değil, veritabanı üyelik kontrolüdür);
- özet aşamasında map-reduce grupları pasaj listesi üzerinden deterministik
  kurulur.

## 4. Neden aşama-başına retrieval (context/cost yönetimi)?

Analiz aşamaları **ham belgeleri asla görmez**. Her aşama kendi amacına
uygun 3-4 sorgu üretir (karşı argüman aşaması ör. *zamanaşımı tarihleri*,
*sözleşme hükümleri*, *usul itirazları* sorar) ve yalnızca en alakalı
10-15 pasajı + onaylı özeti alır. Gerekçeler:

- **Maliyet:** 100+ sayfalık dosyada her aşamaya tüm metni vermek token
  maliyetini kat kat artırır; retrieval ile aşama girdisi sabit boyutta kalır.
- **Kalite:** kısa ve hedefli bağlam, uzun bağlamdaki dikkat dağılmasından
  ("lost in the middle") daha iyi sonuç verir.
- **İstisna — özet aşaması:** özetin *eksiksiz* olması gerekir; burada
  retrieval değil **map-reduce** kullanılır (tüm pasajlar ~9'luk gruplarla
  işlenir, ara bulgular tek reduce çağrısında birleşir). "Kapsam gereken
  yerde map-reduce, isabet gereken yerde retrieval" ayrımı bilinçlidir.

## 5. Neden SQLite?

Uygulama tek kullanıcılı, yerel çalışan bir asistan olarak konumlandı;
SQLite sıfır kurulum, tek dosya yedekleme ve SQLAlchemy sayesinde ileride
PostgreSQL'e geçişte kod değişikliği gerektirmeyen bir başlangıç sunar.
Vektör tarafında da aynı ilke: ChromaDB kalıcı yerel istemcisi. İkisi de
"repo'yu klonla → çalıştır" deneyimini korur (portfolyo projesi için kritik).
Şema migration aracı (Alembic) bilinçli olarak eklenmedi; `create_all`
yeterli ve kurulum sürtünmesi daha düşük.

## 6. Neden Prova Modu karşı argüman çıktısını yeniden kullanır?

Prova soruları sıfırdan üretilmez; **soru bankası Stage 3 çıktısından
derlenir** (karşı argümanlar güç sırasına göre + usul itirazları + eksik
delil riskleri). Üç nedenle:

1. **Tutarlılık:** kullanıcı pakette okuduğu riskle provada yüzleşir; iki
   modül aynı gerçeklik üzerinde çalışır ve sidebar'daki "kapsanan
   argümanlar" listesi pakete birebir eşlenir.
2. **Maliyet:** soru üretimi için ek LLM çağrısı gerekmez; prova çağrıları
   yalnızca özet + karşı argüman raporu + oturum transkripti taşır (ham
   belge yok — Bölüm 4 ile aynı ilke). Kullanıcı somut olgulara değinirse
   en fazla 5 pasaj isteğe bağlı getirilir.
3. **Ölçülebilirlik:** her yanıt bir seed'e bağlandığı için oturum sonu
   raporu "hangi karşı argümanda zayıf kaldınız" sorusuna yapısal olarak
   cevap verebilir.

Oturum akışı basit bir durum makinesidir: zayıf yanıt (≤2/5) → aynı seed'e
bastır (en fazla 2 kez), güçlü yanıt → sonraki seed'e pivot, banka bitti →
kapanış + rapor. Bu determinizm, LLM'in "sohbeti yönetmesine" güvenmek
yerine test edilebilir bir motor sağlar (bkz. `test_rehearsal.py`).

## 7. Güvenilirlik katmanları

- **Tek LLM geçidi** (`services/llm_service.py`): retry (3 deneme, üstel
  bekleme), JSON onarım döngüsü (model kendi bozuk çıktısını düzeltir),
  model seçimi tek yerde.
- **Atıf doğrulama** (`services/citation_verifier.py`): mevzuat atıfı →
  o aşamada RAG ile getirilen madde listesine üyelik (kısaltma
  toleranslı); pasaj atıfı → davaya aitlik. Başarısızlar hem bulgunun
  üstünde işaretlenir hem `unverified_citations_json`'da saklanır.
- **İnsan onay kapısı:** özet onaylanmadan pipeline endpoint'i çalışmaz.
- **DEMO_MODE:** sunum sırasında ağ/anahtar riskini sıfırlamak için tüm
  akış (SSE zamanlamaları ve streaming dahil) önceden üretilmiş kurgusal
  paketle, LLM'siz aynen oynatılır.

## 8. Bilinen ödünleşimler

- Passage/embedding indeksleme upload isteği içinde senkron çalışır; büyük
  dosyalarda kuyruk (ör. arq/celery) daha doğru olur — tek kullanıcılı
  hedefte basitlik tercih edildi.
- Prova değerlendirmesi yanıt başına ayrı LLM çağrısıdır (yanıt + değerlendirme
  tek çağrıda birleştirilebilirdi); ayrıştırma, değerlendirme şemasının
  bağımsız test edilebilmesi ve sohbet kalitesinin düşmemesi için seçildi.
- `sentence-transformers` ilk kurulumda büyük indirme gerektirir; karşılığında
  embedding tamamen yerel ve ücretsizdir.
