// Main output screen: tabbed professional report view with clickable
// document citations, hover article popovers and unverified-citation
// warning badges.

import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../lib/api.js";
import ArticleCite from "../components/ArticleCite.jsx";
import { PassageCite } from "../components/PassagePanel.jsx";
import {
  Card,
  ErrorBox,
  PrimaryButton,
  SecondaryButton,
  Spinner,
  StrengthDots,
  WarningBadge,
} from "../components/ui.jsx";

const TABS = [
  ["summary", "Özet"],
  ["memo", "Araştırma Memosu"],
  ["sw", "Güçlü / Zayıf"],
  ["counter", "Karşı Argümanlar"],
  ["draft", "Taslak"],
];

export default function PackagePage() {
  const { caseId } = useParams();
  const [pkg, setPkg] = useState(null);
  const [summary, setSummary] = useState(null);
  const [tab, setTab] = useState("summary");
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);

  const reload = () =>
    Promise.all([api.getPackage(caseId), api.getSummary(caseId)])
      .then(([packageData, summaryData]) => {
        setPkg(packageData);
        setSummary(summaryData.summary);
      })
      .catch((requestError) => setError(requestError.message))
      .finally(() => setLoading(false));

  useEffect(() => {
    reload();
  }, [caseId]); // eslint-disable-line react-hooks/exhaustive-deps

  if (loading) return <Spinner label="Paket yükleniyor…" />;
  if (error && !pkg) return <ErrorBox message={error} />;

  const unverifiedCount = pkg.unverified_citations?.length ?? 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-100 [font-family:var(--font-serif-display)]">
            Hazırlık Paketi
          </h1>
          {unverifiedCount > 0 && (
            <p className="mt-1">
              <WarningBadge>{unverifiedCount} doğrulanamayan atıf</WarningBadge>
            </p>
          )}
        </div>
        <div className="flex gap-3">
          <a href={`/api/cases/${caseId}/package/pdf`} target="_blank" rel="noreferrer">
            <SecondaryButton>📥 Paketi PDF İndir</SecondaryButton>
          </a>
          <Link to={`/cases/${caseId}/rehearsal`}>
            <PrimaryButton className="!bg-crimson-500 !text-white hover:!bg-crimson-600">
              ⚔️ Provayı Başlat
            </PrimaryButton>
          </Link>
        </div>
      </div>

      {/* tabs */}
      <div className="flex flex-wrap gap-1 border-b border-navy-700">
        {TABS.map(([key, label]) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={`px-4 py-2.5 text-sm font-medium border-b-2 -mb-px transition-colors ${
              tab === key
                ? "border-gold-500 text-gold-400"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "summary" && <SummaryTab summary={summary} />}
      {tab === "memo" && <MemoTab memo={pkg.research_memo} />}
      {tab === "sw" && <StrengthsTab data={pkg.strengths_weaknesses} />}
      {tab === "counter" && <CounterTab data={pkg.counter_arguments} />}
      {tab === "draft" && <DraftTab caseId={caseId} pkg={pkg} onGenerated={reload} />}
    </div>
  );
}

function SummaryTab({ summary }) {
  if (!summary) return null;
  return (
    <div className="grid lg:grid-cols-2 gap-5 prose-legal">
      <Card title="Taraflar">
        <dl className="text-sm space-y-2">
          <div>
            <dt className="text-xs text-slate-500">Davacı</dt>
            <dd className="text-slate-200">{summary.parties.davaci || "—"}</dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Davalı</dt>
            <dd className="text-slate-200">{summary.parties.davali || "—"}</dd>
          </div>
        </dl>
        <h4 className="text-xs text-slate-500 mt-4 mb-1">Uyuşmazlık Konusu</h4>
        <p className="text-sm text-slate-200">{summary.dispute_subject}</p>
        <h4 className="text-xs text-slate-500 mt-4 mb-1">Talepler</h4>
        <ul className="text-sm text-slate-200 list-disc list-inside space-y-1">
          {summary.claims.map((claim, index) => (
            <li key={index}>{claim}</li>
          ))}
        </ul>
      </Card>
      <Card title="Olay Kronolojisi">
        <ol className="relative border-l border-navy-600 ml-2 space-y-4">
          {summary.event_chronology.map((item, index) => (
            <li key={index} className="ml-4">
              <span className="absolute -left-1.5 mt-1.5 w-3 h-3 rounded-full bg-gold-500" />
              <p className="text-xs text-gold-300">{item.date || "tarih belirsiz"}</p>
              <p className="text-sm text-slate-200">
                {item.event} <PassageCite passageId={item.source_passage_id} label="kaynak" />
              </p>
            </li>
          ))}
        </ol>
      </Card>
      <Card title="Kilit Deliller" className="lg:col-span-2">
        <ul className="grid sm:grid-cols-2 gap-2">
          {summary.key_evidence.map((item, index) => (
            <li key={index} className="text-sm text-slate-200 bg-navy-800 rounded-lg px-3 py-2">
              🗂 {item.evidence} <PassageCite passageId={item.source_passage_id} label="kaynak" />
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

function MemoTab({ memo }) {
  if (!memo?.memo_items?.length)
    return <p className="text-sm text-slate-400">Memo bulunamadı.</p>;
  return (
    <div className="space-y-4">
      {memo.memo_items.map((item, index) => (
        <Card key={index}>
          <div className="flex items-start justify-between gap-3">
            <h3 className="text-base font-semibold text-slate-100">
              <ArticleCite kanun={item.kanun} maddeNo={item.madde_no} unverified={item.dogrulanamadi} />
            </h3>
            {item.dogrulanamadi && <WarningBadge />}
          </div>
          <p className="text-sm text-slate-300 mt-3">{item.why_relevant}</p>
          <p className="text-sm text-slate-400 mt-2">
            <span className="text-xs uppercase tracking-wide text-slate-500 mr-2">Somut bağlantı:</span>
            {item.connection_to_case}
            {item.related_passage_ids.map((passageId) => (
              <PassageCite key={passageId} passageId={passageId} label={`pasaj #${passageId}`} />
            ))}
          </p>
        </Card>
      ))}
    </div>
  );
}

function StrengthsTab({ data }) {
  if (!data) return <p className="text-sm text-slate-400">Analiz bulunamadı.</p>;
  return (
    <div className="grid lg:grid-cols-2 gap-5">
      <Card title="Güçlü Yönler">
        <ul className="space-y-4">
          {data.strengths.map((item, index) => (
            <li key={index} className="border-l-2 border-emerald-600 pl-3">
              <p className="text-sm text-slate-200">✓ {item.finding}</p>
              <p className="text-xs text-slate-400 mt-1">
                {item.supporting_article && (
                  <ArticleCite
                    kanun={item.supporting_article.kanun}
                    maddeNo={item.supporting_article.madde_no}
                    unverified={item.supporting_article.dogrulanamadi}
                  />
                )}
                {item.source_passage_ids.map((passageId) => (
                  <PassageCite key={passageId} passageId={passageId} label={`pasaj #${passageId}`} />
                ))}
              </p>
            </li>
          ))}
        </ul>
      </Card>
      <Card title="Zayıf Yönler">
        <ul className="space-y-4">
          {data.weaknesses.map((item, index) => (
            <li key={index} className="border-l-2 border-crimson-500 pl-3">
              <p className="text-sm text-slate-200">✗ {item.finding}</p>
              <p className="text-xs text-slate-400 mt-1 italic">{item.risk_explanation}</p>
              <p className="text-xs mt-1">
                {item.source_passage_ids.map((passageId) => (
                  <PassageCite key={passageId} passageId={passageId} label={`pasaj #${passageId}`} />
                ))}
              </p>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

function CounterTab({ data }) {
  if (!data) return <p className="text-sm text-slate-400">Rapor bulunamadı.</p>;
  return (
    <div className="space-y-5">
      <Card title="Karşı Argümanlar">
        <ul className="space-y-5">
          {data.counter_arguments.map((item, index) => (
            <li key={index} className="bg-navy-800 rounded-lg p-4">
              <div className="flex items-center justify-between gap-3 mb-2">
                <StrengthDots value={item.strength_rating} />
                {item.supporting_article && (
                  <ArticleCite
                    kanun={item.supporting_article.kanun}
                    maddeNo={item.supporting_article.madde_no}
                    unverified={item.supporting_article.dogrulanamadi}
                  />
                )}
              </div>
              <p className="text-sm text-slate-100 font-medium">⚔ {item.argument}</p>
              {item.suggested_response && (
                <p className="text-xs text-emerald-300/90 mt-2 bg-navy-900 rounded p-2">
                  <span className="uppercase tracking-wide text-[10px] text-emerald-500 block mb-1">
                    Önerilen yanıt
                  </span>
                  {item.suggested_response}
                </p>
              )}
              <p className="text-xs mt-2">
                {item.source_passage_ids?.map((passageId) => (
                  <PassageCite key={passageId} passageId={passageId} label={`pasaj #${passageId}`} />
                ))}
              </p>
            </li>
          ))}
        </ul>
      </Card>
      <div className="grid lg:grid-cols-2 gap-5">
        <Card title="Usul İtirazları">
          <ul className="space-y-3">
            {data.procedural_objections.map((item, index) => (
              <li key={index} className="text-sm">
                <span className="inline-block px-2 py-0.5 rounded bg-crimson-600/30 border border-crimson-500/40 text-crimson-500 text-[11px] uppercase tracking-wide mr-2">
                  {item.objection_type}
                </span>
                <span className="text-slate-200">{item.explanation}</span>{" "}
                {item.supporting_article && (
                  <ArticleCite
                    kanun={item.supporting_article.kanun}
                    maddeNo={item.supporting_article.madde_no}
                    unverified={item.supporting_article.dogrulanamadi}
                  />
                )}
              </li>
            ))}
            {data.procedural_objections.length === 0 && (
              <li className="text-sm text-slate-500">Usul itirazı riski tespit edilmedi.</li>
            )}
          </ul>
        </Card>
        <Card title="Eksik Delil Riskleri">
          <ul className="space-y-3">
            {data.missing_evidence_risks.map((item, index) => (
              <li key={index} className="text-sm">
                <p className="text-slate-200">⚠ {item.risk}</p>
                <p className="text-xs text-slate-400 mt-0.5">{item.explanation}</p>
              </li>
            ))}
            {data.missing_evidence_risks.length === 0 && (
              <li className="text-sm text-slate-500">Eksik delil riski tespit edilmedi.</li>
            )}
          </ul>
        </Card>
      </div>
    </div>
  );
}

function DraftTab({ caseId, pkg, onGenerated }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const generate = async (draftType) => {
    setBusy(true);
    setError(null);
    try {
      await api.generateDraft(caseId, draftType);
      await onGenerated();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-3">
        <SecondaryButton onClick={() => generate("dilekce")} disabled={busy}>
          {busy ? "Oluşturuluyor…" : "📜 Dilekçe Taslağı Oluştur"}
        </SecondaryButton>
        <SecondaryButton onClick={() => generate("degerlendirme_notu")} disabled={busy}>
          {busy ? "Oluşturuluyor…" : "🗒 Değerlendirme Notu Oluştur"}
        </SecondaryButton>
      </div>
      <ErrorBox message={error} />
      {pkg.draft_text ? (
        <Card>
          <pre className="whitespace-pre-wrap text-sm text-slate-200 leading-relaxed [font-family:var(--font-serif-display)]">
            {pkg.draft_text}
          </pre>
        </Card>
      ) : (
        !busy && (
          <p className="text-sm text-slate-400">
            Henüz taslak oluşturulmadı. Yukarıdan taslak türünü seçin.
          </p>
        )
      )}
    </div>
  );
}
