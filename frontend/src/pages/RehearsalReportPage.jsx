import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../lib/api.js";
import ArticleCite from "../components/ArticleCite.jsx";
import { Card, ErrorBox, SecondaryButton, Spinner } from "../components/ui.jsx";

const HANDLED_STYLES = {
  iyi: "bg-emerald-950/40 border-emerald-700 text-emerald-300",
  orta: "bg-yellow-950/30 border-yellow-800 text-yellow-300",
  zayif: "bg-red-950/40 border-red-800 text-red-300",
  ele_alinmadi: "bg-navy-800 border-navy-600 text-slate-400",
};

const HANDLED_LABELS = {
  iyi: "İyi savundu",
  orta: "Orta",
  zayif: "Zayıf kaldı",
  ele_alinmadi: "Ele alınmadı",
};

export default function RehearsalReportPage() {
  const { sessionId } = useParams();
  const [report, setReport] = useState(null);
  const [session, setSession] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    Promise.all([api.getRehearsalReport(sessionId), api.getRehearsalSession(sessionId)])
      .then(([reportData, sessionData]) => {
        setReport(reportData);
        setSession(sessionData);
      })
      .catch((requestError) => setError(requestError.message));
  }, [sessionId]);

  if (error) return <ErrorBox message={error} />;
  if (!report) return <Spinner label="Rapor yükleniyor…" />;

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-semibold text-slate-100 [font-family:var(--font-serif-display)]">
          Prova Raporu
        </h1>
        <div className="flex gap-3">
          <a href={`/api/rehearsal/${sessionId}/report/pdf`} target="_blank" rel="noreferrer">
            <SecondaryButton>📥 Raporu PDF İndir</SecondaryButton>
          </a>
          {session && (
            <Link to={`/cases/${session.case_id}/package`}>
              <SecondaryButton>← Pakete Dön</SecondaryButton>
            </Link>
          )}
        </div>
      </div>

      <Card>
        <div className="flex items-center gap-6">
          <div className="text-center">
            <div className="text-5xl font-bold text-gold-400 [font-family:var(--font-serif-display)]">
              {report.overall_score}
              <span className="text-xl text-slate-500">/5</span>
            </div>
            <p className="text-[10px] uppercase tracking-widest text-slate-500 mt-1">Genel Puan</p>
          </div>
          <p className="text-sm text-slate-300 leading-relaxed flex-1">{report.overall_summary}</p>
        </div>
      </Card>

      <div className="grid sm:grid-cols-2 gap-5">
        {report.strongest_answer && (
          <Card title="En Güçlü Yanıt">
            <p className="text-xs text-slate-500 mb-1">Soru: {report.strongest_answer.question}</p>
            <blockquote className="text-sm text-slate-200 border-l-2 border-emerald-500 pl-3 italic">
              "{report.strongest_answer.answer_excerpt}"
            </blockquote>
            <p className="text-xs text-emerald-300 mt-2">{report.strongest_answer.comment}</p>
          </Card>
        )}
        {report.weakest_answer && (
          <Card title="En Zayıf Yanıt">
            <p className="text-xs text-slate-500 mb-1">Soru: {report.weakest_answer.question}</p>
            <blockquote className="text-sm text-slate-200 border-l-2 border-crimson-500 pl-3 italic">
              "{report.weakest_answer.answer_excerpt}"
            </blockquote>
            <p className="text-xs text-red-300 mt-2">{report.weakest_answer.comment}</p>
          </Card>
        )}
      </div>

      <Card title="Karşı Argüman Performansı">
        <ul className="space-y-2">
          {report.counter_argument_performance.map((item, index) => (
            <li key={index} className="flex items-start gap-3 text-sm">
              <span
                className={`shrink-0 mt-0.5 px-2 py-0.5 rounded-full border text-[11px] ${HANDLED_STYLES[item.handled]}`}
              >
                {HANDLED_LABELS[item.handled]}
              </span>
              <div>
                <p className="text-slate-200">{item.argument}</p>
                {item.note && <p className="text-xs text-slate-400 mt-0.5">{item.note}</p>}
              </div>
            </li>
          ))}
        </ul>
      </Card>

      <div className="grid sm:grid-cols-2 gap-5">
        <Card title="Çalışılması Önerilen Maddeler">
          <ul className="space-y-2 text-sm">
            {report.recommended_articles.map((article, index) => (
              <li key={index}>
                <ArticleCite kanun={article.kanun} maddeNo={article.madde_no} />
                <span className="text-slate-400 text-xs ml-1">{article.reason}</span>
              </li>
            ))}
            {report.recommended_articles.length === 0 && (
              <li className="text-slate-500 text-sm">Öneri yok.</li>
            )}
          </ul>
        </Card>
        <Card title="Duruşma Öncesi Öneriler">
          <ol className="list-decimal list-inside space-y-2 text-sm text-slate-300">
            {report.recommendations.map((recommendation, index) => (
              <li key={index}>{recommendation}</li>
            ))}
          </ol>
        </Card>
      </div>

      {session?.messages?.length > 0 && (
        <Card title="Tam Transkript">
          <div className="space-y-3 max-h-96 overflow-y-auto thin-scroll">
            {session.messages.map((message, index) => (
              <div key={index} className="text-sm">
                <span
                  className={`text-[10px] uppercase tracking-wider ${
                    message.role === "ai" ? "text-crimson-500" : "text-gold-400"
                  }`}
                >
                  {message.role === "ai" ? "Karşı Taraf Vekili" : "Siz"}
                  {message.evaluation && ` · ${message.evaluation.answer_strength}/5`}
                </span>
                <p className="text-slate-300 whitespace-pre-wrap">{message.content}</p>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
