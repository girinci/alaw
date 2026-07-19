import { Link } from "react-router-dom";

const STEPS = [
  {
    number: "01",
    title: "Belgelerinizi yükleyin",
    text: "Dilekçe, cevap dilekçesi, sözleşme, deliller… PDF olarak sürükleyip bırakın; ALaw her belgeyi pasaj pasaj indeksler.",
  },
  {
    number: "02",
    title: "Hazırlık paketinizi alın",
    text: "Dava özeti, mevzuat memosu, güçlü/zayıf yön analizi ve karşı argüman raporu — her bulgu kaynağına bağlı, tek tıkla doğrulanabilir.",
  },
  {
    number: "03",
    title: "Duruşmaya prova yaparak gidin",
    text: "Prova Modu'nda yapay zekâ karşı taraf vekili rolüne girer, sizi en sert sorularla sınar ve performans raporu çıkarır.",
  },
];

const FEATURES = [
  ["📎", "Pasaj Düzeyinde Atıf", "Her bulgu [dosya.pdf, s.2] biçiminde kaynağına bağlanır; tıklayınca tam pasaj açılır."],
  ["🛡️", "Halüsinasyon Önlemi", "Doğrulanamayan mevzuat veya belge atıfları sarı rozetle açıkça işaretlenir."],
  ["⚔️", "Prova Modu", "Karşı argüman raporundan beslenen soru bankasıyla gerçekçi duruşma provası."],
  ["📚", "Türk Mevzuatına Özel RAG", "TBK, İş Kanunu, TKHK maddeleri anlamsal aramayla davanıza bağlanır."],
];

export default function Home() {
  return (
    <div className="space-y-16">
      {/* hero */}
      <section className="text-center pt-10 pb-4">
        <p className="text-gold-400 text-sm uppercase tracking-[0.25em] mb-4">
          AI hazırlar · insan karar verir
        </p>
        <h1 className="text-4xl sm:text-5xl font-bold text-slate-100 [font-family:var(--font-serif-display)] leading-tight max-w-3xl mx-auto">
          Dosya hazırlığınızı dakikalara indirin,{" "}
          <span className="text-gold-400">duruşmaya prova yaparak gidin.</span>
        </h1>
        <p className="mt-6 text-slate-400 max-w-2xl mx-auto leading-relaxed">
          ALaw; dava belgelerinizden dakikalar içinde atıflı bir hazırlık paketi üretir:
          özet, mevzuat memosu, güçlü/zayıf yön analizi, karşı argüman raporu ve isteğe
          bağlı taslak. Ardından yapay zekâ karşı taraf vekili rolünde sizi provaya alır.
        </p>
        <div className="mt-8 flex justify-center gap-4">
          <Link
            to="/cases/new"
            className="px-6 py-3 rounded-md font-semibold bg-gold-500 text-navy-950 hover:bg-gold-400 transition-colors"
          >
            Yeni Dosya Oluştur
          </Link>
          <Link
            to="/cases"
            className="px-6 py-3 rounded-md font-medium border border-navy-500 text-slate-200 hover:border-gold-500 hover:text-gold-300 transition-colors"
          >
            Dosyalarım
          </Link>
        </div>
      </section>

      {/* how it works */}
      <section>
        <h2 className="text-center text-2xl font-semibold text-slate-100 mb-8 [font-family:var(--font-serif-display)]">
          Nasıl çalışır?
        </h2>
        <div className="grid sm:grid-cols-3 gap-6">
          {STEPS.map((step) => (
            <div
              key={step.number}
              className="bg-navy-900 border border-navy-700 rounded-xl p-6 hover:border-gold-600/50 transition-colors"
            >
              <div className="text-gold-500 text-3xl font-bold [font-family:var(--font-serif-display)] mb-3">
                {step.number}
              </div>
              <h3 className="font-semibold text-slate-100 mb-2">{step.title}</h3>
              <p className="text-sm text-slate-400 leading-relaxed">{step.text}</p>
            </div>
          ))}
        </div>
      </section>

      {/* features */}
      <section className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {FEATURES.map(([icon, title, text]) => (
          <div key={title} className="bg-navy-800/60 border border-navy-700 rounded-lg p-5">
            <div className="text-2xl mb-2">{icon}</div>
            <h3 className="text-sm font-semibold text-gold-300 mb-1">{title}</h3>
            <p className="text-xs text-slate-400 leading-relaxed">{text}</p>
          </div>
        ))}
      </section>

      {/* disclaimer */}
      <section className="bg-navy-900 border border-navy-600 rounded-xl p-6 text-center">
        <h3 className="text-sm font-semibold text-gold-400 uppercase tracking-wider mb-2">
          Yasal Uyarı
        </h3>
        <p className="text-sm text-slate-400 max-w-3xl mx-auto leading-relaxed">
          ALaw bir hazırlık ve analiz aracıdır; hukuki tavsiye niteliği taşımaz. Üretilen
          tüm içerik, kaynak atıflarıyla birlikte hukukçunun denetimine sunulur; nihai
          değerlendirme ve karar her zaman kullanıcının sorumluluğundadır.
        </p>
      </section>
    </div>
  );
}
