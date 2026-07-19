// Live pipeline progress over SSE; completed stages expand as
// collapsible panels while later stages keep running.

import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { streamSSE } from "../lib/api.js";
import { Card, ErrorBox, PrimaryButton } from "../components/ui.jsx";

const STAGE_TITLES = {
  memo: "Hukuki Araştırma Memosu",
  strengths_weaknesses: "Güçlü / Zayıf Yön Analizi",
  counter_arguments: "Karşı Argüman Raporu",
};

export default function Preparation() {
  const { caseId } = useParams();
  const navigate = useNavigate();
  const [steps, setSteps] = useState([]); // {step,label,status}
  const [stages, setStages] = useState([]); // {stage, payload}
  const [error, setError] = useState(null);
  const [done, setDone] = useState(false);
  const startedRef = useRef(false);

  useEffect(() => {
    if (startedRef.current) return; // guard against StrictMode double-run
    startedRef.current = true;

    streamSSE(`/api/cases/${caseId}/prepare`, {}, {
      progress: (data) =>
        setSteps((previous) => {
          const next = previous.filter((step) => step.step !== data.step);
          return [...next, data].sort((a, b) => a.step - b.step);
        }),
      stage_complete: (data) => setStages((previous) => [...previous, data]),
      done: () => setDone(true),
      error: (data) => setError(data.detail),
    }).catch((streamError) => setError(streamError.message));
  }, [caseId]);

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <h1 className="text-2xl font-semibold text-slate-100 [font-family:var(--font-serif-display)]">
        Hazırlık Paketi Oluşturuluyor
      </h1>

      <Card>
        <ol className="space-y-3">
          {steps.map((step) => (
            <li key={step.step} className="flex items-center gap-3 text-sm">
              {step.status === "done" ? (
                <span className="w-6 h-6 rounded-full bg-emerald-900 border border-emerald-600 text-emerald-300 flex items-center justify-center text-xs">
                  ✓
                </span>
              ) : (
                <span className="w-6 h-6 rounded-full border-2 border-navy-500 border-t-gold-400 animate-spin" />
              )}
              <span className={step.status === "done" ? "text-slate-400" : "text-slate-100"}>
                {step.label}
              </span>
            </li>
          ))}
          {steps.length === 0 && !error && (
            <li className="text-sm text-slate-400">Bağlantı kuruluyor…</li>
          )}
        </ol>
      </Card>

      {stages.map(({ stage, payload }) => (
        <StagePanel key={stage} stage={stage} payload={payload} />
      ))}

      <ErrorBox message={error} />

      {done && (
        <div className="flex justify-end">
          <PrimaryButton onClick={() => navigate(`/cases/${caseId}/package`)}>
            Hazırlık Paketini Aç →
          </PrimaryButton>
        </div>
      )}
    </div>
  );
}

function StagePanel({ stage, payload }) {
  const [open, setOpen] = useState(false);
  const summaryLine = buildSummaryLine(stage, payload);
  return (
    <div className="bg-navy-900 border border-navy-700 rounded-xl overflow-hidden">
      <button
        onClick={() => setOpen((value) => !value)}
        className="w-full flex items-center justify-between px-5 py-4 text-left hover:bg-navy-800 transition-colors"
      >
        <div>
          <span className="text-sm font-semibold text-gold-400">{STAGE_TITLES[stage]}</span>
          <span className="block text-xs text-slate-500 mt-0.5">{summaryLine}</span>
        </div>
        <span className="text-slate-500">{open ? "▲" : "▼"}</span>
      </button>
      {open && (
        <pre className="px-5 pb-5 text-xs text-slate-300 whitespace-pre-wrap max-h-72 overflow-y-auto thin-scroll">
          {previewText(stage, payload)}
        </pre>
      )}
    </div>
  );
}

function buildSummaryLine(stage, payload) {
  if (stage === "memo") return `${payload.memo_items?.length ?? 0} madde bağlantısı bulundu`;
  if (stage === "strengths_weaknesses")
    return `${payload.strengths?.length ?? 0} güçlü, ${payload.weaknesses?.length ?? 0} zayıf yön`;
  if (stage === "counter_arguments")
    return `${payload.counter_arguments?.length ?? 0} karşı argüman, ${
      payload.procedural_objections?.length ?? 0
    } usul itirazı`;
  return "";
}

function previewText(stage, payload) {
  if (stage === "memo")
    return (payload.memo_items || [])
      .map((item) => `• ${item.kanun} m.${item.madde_no} — ${item.why_relevant}`)
      .join("\n");
  if (stage === "strengths_weaknesses")
    return [
      ...(payload.strengths || []).map((item) => `✓ ${item.finding}`),
      ...(payload.weaknesses || []).map((item) => `✗ ${item.finding}`),
    ].join("\n");
  if (stage === "counter_arguments")
    return (payload.counter_arguments || [])
      .map((item) => `⚔ (${item.strength_rating}/5) ${item.argument}`)
      .join("\n");
  return JSON.stringify(payload, null, 2);
}
