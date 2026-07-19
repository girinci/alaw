import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../lib/api.js";
import { Card, ErrorBox, Spinner } from "../components/ui.jsx";

const DOC_TYPE_LABELS = {
  dilekce: "Dava Dilekçesi",
  cevap_dilekcesi: "Cevap Dilekçesi",
  sozlesme: "Sözleşme",
  delil: "Delil",
  bilirkisi_raporu: "Bilirkişi Raporu",
  tanik_beyani: "Tanık Beyanı",
  diger: "Diğer",
};

export default function CaseDetail() {
  const { caseId } = useParams();
  const [caseData, setCaseData] = useState(null);
  const [rehearsals, setRehearsals] = useState([]);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.getCase(caseId).then(setCaseData).catch((requestError) => setError(requestError.message));
    api.listRehearsals(caseId).then(setRehearsals).catch(() => {});
  }, [caseId]);

  if (error) return <ErrorBox message={error} />;
  if (!caseData) return <Spinner />;

  const nextStep = {
    uploaded: { to: `/cases/${caseId}/summary`, label: "Özeti İncele →" },
    summary_review: { to: `/cases/${caseId}/summary`, label: "Özeti İncele →" },
    analysis: { to: `/cases/${caseId}/prepare`, label: "Analiz Durumu →" },
    completed: { to: `/cases/${caseId}/package`, label: "Hazırlık Paketini Aç →" },
  }[caseData.status];

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100 [font-family:var(--font-serif-display)]">
            {caseData.title}
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            {caseData.represented_party === "davali" ? "Davalı" : "Davacı"} vekili ·{" "}
            {new Date(caseData.created_at).toLocaleDateString("tr-TR")}
          </p>
        </div>
        {nextStep && (
          <Link
            to={nextStep.to}
            className="px-4 py-2 rounded-md text-sm font-semibold bg-gold-500 text-navy-950 hover:bg-gold-400 transition-colors"
          >
            {nextStep.label}
          </Link>
        )}
      </div>

      <Card title={`Belgeler (${caseData.documents.length})`}>
        <ul className="grid sm:grid-cols-2 gap-2">
          {caseData.documents.map((document) => (
            <li
              key={document.id}
              className="flex items-center gap-3 bg-navy-800 rounded-lg px-3 py-2.5 text-sm"
            >
              <span>📄</span>
              <div className="min-w-0">
                <p className="text-slate-200 truncate">{document.file_name}</p>
                <p className="text-[11px] text-slate-500">
                  {DOC_TYPE_LABELS[document.document_type]} · {document.page_count} sayfa
                </p>
              </div>
            </li>
          ))}
        </ul>
      </Card>

      <Card title={`Geçmiş Prova Oturumları (${rehearsals.length})`}>
        {rehearsals.length === 0 && (
          <p className="text-sm text-slate-500">Henüz prova yapılmadı.</p>
        )}
        <ul className="space-y-2">
          {rehearsals.map((session) => (
            <li
              key={session.id}
              className="flex items-center justify-between bg-navy-800 rounded-lg px-4 py-3 text-sm"
            >
              <div>
                <p className="text-slate-200">
                  {new Date(session.started_at).toLocaleString("tr-TR")}
                </p>
                <p className="text-[11px] text-slate-500">
                  {session.messages.length} mesaj ·{" "}
                  {session.ended_at ? "tamamlandı" : "yarım kaldı"}
                </p>
              </div>
              {session.has_report ? (
                <Link
                  to={`/rehearsal/${session.id}/report`}
                  className="text-gold-400 hover:text-gold-300 text-xs font-medium"
                >
                  Raporu Gör →
                </Link>
              ) : (
                <span className="text-xs text-slate-600">rapor yok</span>
              )}
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
