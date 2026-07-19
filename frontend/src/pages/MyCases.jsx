import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api.js";
import { ErrorBox, Spinner } from "../components/ui.jsx";

const STATUS_LABELS = {
  uploaded: ["Belgeler yüklendi", "bg-navy-700 text-slate-300"],
  summary_review: ["Özet incelemede", "bg-yellow-950/50 text-yellow-300 border border-yellow-800"],
  analysis: ["Analiz sürüyor", "bg-blue-950/50 text-blue-300 border border-blue-800"],
  completed: ["Paket hazır", "bg-emerald-950/50 text-emerald-300 border border-emerald-800"],
};

const CASE_TYPE_LABELS = {
  is_hukuku: "İş Hukuku",
  borclar: "Borçlar",
  tuketici: "Tüketici",
  kira: "Kira",
  aile: "Aile",
  diger: "Diğer",
};

export default function MyCases() {
  const [cases, setCases] = useState(null);
  const [error, setError] = useState(null);

  const load = () =>
    api.listCases().then(setCases).catch((requestError) => setError(requestError.message));

  useEffect(() => {
    load();
  }, []);

  const remove = async (caseId) => {
    // eslint-disable-next-line no-alert
    if (!window.confirm("Bu dosya ve tüm analizleri kalıcı olarak silinecek. Emin misiniz?")) return;
    try {
      await api.deleteCase(caseId);
      await load();
    } catch (requestError) {
      setError(requestError.message);
    }
  };

  if (error) return <ErrorBox message={error} />;
  if (!cases) return <Spinner label="Dosyalar yükleniyor…" />;

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-100 [font-family:var(--font-serif-display)]">
          Dosyalarım
        </h1>
        <Link
          to="/cases/new"
          className="px-4 py-2 rounded-md text-sm font-semibold bg-gold-500 text-navy-950 hover:bg-gold-400 transition-colors"
        >
          + Yeni Dosya
        </Link>
      </div>

      {cases.length === 0 && (
        <p className="text-slate-400 text-sm text-center py-16">
          Henüz dosya yok.{" "}
          <Link to="/cases/new" className="text-gold-400 underline">
            İlk dosyanızı oluşturun.
          </Link>
        </p>
      )}

      <ul className="space-y-3">
        {cases.map((caseItem) => {
          const [statusLabel, statusClass] =
            STATUS_LABELS[caseItem.status] || STATUS_LABELS.uploaded;
          return (
            <li
              key={caseItem.id}
              className="bg-navy-900 border border-navy-700 rounded-xl px-5 py-4 flex items-center gap-4 hover:border-gold-600/40 transition-colors"
            >
              <div className="flex-1 min-w-0">
                <Link
                  to={`/cases/${caseItem.id}`}
                  className="text-slate-100 font-medium hover:text-gold-300 truncate block"
                >
                  {caseItem.title}
                </Link>
                <p className="text-xs text-slate-500 mt-1">
                  {CASE_TYPE_LABELS[caseItem.case_type] || "Tür belirsiz"} ·{" "}
                  {caseItem.represented_party === "davali" ? "Davalı" : "Davacı"} vekili ·{" "}
                  {new Date(caseItem.created_at).toLocaleDateString("tr-TR")}
                </p>
              </div>
              <span className={`text-[11px] px-2.5 py-1 rounded-full ${statusClass}`}>
                {statusLabel}
              </span>
              <button
                onClick={() => remove(caseItem.id)}
                className="text-slate-600 hover:text-red-400 text-lg px-1"
                title="Dosyayı sil"
              >
                🗑
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
