// Courtroom-style rehearsal chat (Module D). Opposing counsel messages
// use a dark-red accent; a sidebar checklist fills up as counter-
// arguments are covered. "Anlık Geri Bildirim" toggles per-answer
// evaluations inline.

import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, streamSSE } from "../lib/api.js";
import ArticleCite from "../components/ArticleCite.jsx";
import { ErrorBox, PrimaryButton, SecondaryButton } from "../components/ui.jsx";

const KIND_LABELS = {
  counter_argument: "Karşı argüman",
  procedural_objection: "Usul itirazı",
  missing_evidence: "Eksik delil",
};

export default function RehearsalPage() {
  const { caseId } = useParams();
  const navigate = useNavigate();

  const [sessionId, setSessionId] = useState(null);
  const [bank, setBank] = useState([]);
  const [coveredIds, setCoveredIds] = useState([]);
  const [messages, setMessages] = useState([]); // {role, content, evaluation?}
  const [streamingText, setStreamingText] = useState(null);
  const [answer, setAnswer] = useState("");
  const [instantFeedback, setInstantFeedback] = useState(false);
  const [closed, setClosed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [ending, setEnding] = useState(false);
  const [error, setError] = useState(null);
  const startedRef = useRef(false);
  const scrollRef = useRef(null);
  const pendingEvaluation = useRef(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, streamingText]);

  useEffect(() => {
    if (startedRef.current) return;
    startedRef.current = true;
    setBusy(true);
    streamSSE(`/api/cases/${caseId}/rehearsal`, {}, {
      session: (data) => {
        setSessionId(data.session_id);
        setBank(data.question_bank);
        setStreamingText("");
      },
      token: (data) => setStreamingText((previous) => (previous ?? "") + data.text),
      message_complete: (data) => {
        setStreamingText(null);
        setMessages((previous) => [...previous, { role: "ai", content: data.content }]);
        setCoveredIds(data.covered_seed_ids);
        setClosed(data.closed);
        setBusy(false);
      },
      error: (data) => {
        setError(data.detail);
        setBusy(false);
      },
    }).catch((streamError) => {
      setError(streamError.message);
      setBusy(false);
    });
  }, [caseId]);

  const send = async () => {
    const text = answer.trim();
    if (!text || busy || !sessionId) return;
    setAnswer("");
    setBusy(true);
    setError(null);
    setMessages((previous) => [...previous, { role: "user", content: text }]);
    pendingEvaluation.current = null;

    try {
      await streamSSE(
        `/api/rehearsal/${sessionId}/answer`,
        { body: JSON.stringify({ answer: text }) },
        {
          evaluation: (data) => {
            pendingEvaluation.current = data;
            // attach evaluation to the just-sent user message
            setMessages((previous) =>
              previous.map((message, index) =>
                index === previous.length - 1 && message.role === "user"
                  ? { ...message, evaluation: data }
                  : message
              )
            );
          },
          token: (data) => setStreamingText((previous) => (previous ?? "") + data.text),
          message_complete: (data) => {
            setStreamingText(null);
            setMessages((previous) => [...previous, { role: "ai", content: data.content }]);
            setCoveredIds(data.covered_seed_ids);
            setClosed(data.closed);
          },
          error: (data) => setError(data.detail),
        }
      );
    } catch (streamError) {
      setError(streamError.message);
    } finally {
      setBusy(false);
    }
  };

  const endSession = async () => {
    if (!sessionId) return;
    setEnding(true);
    try {
      await api.endRehearsal(sessionId);
      navigate(`/rehearsal/${sessionId}/report`);
    } catch (requestError) {
      setError(requestError.message);
      setEnding(false);
    }
  };

  return (
    <div className="grid lg:grid-cols-[1fr_290px] gap-6 h-[calc(100vh-14rem)] min-h-[480px]">
      {/* chat column */}
      <div className="flex flex-col bg-navy-900 border border-navy-700 rounded-xl overflow-hidden">
        <div className="flex items-center justify-between px-5 py-3 border-b border-navy-700 bg-navy-800">
          <div>
            <h1 className="text-sm font-semibold text-slate-100">⚖️ Duruşma Provası</h1>
            <p className="text-[11px] text-slate-500">Karşı Taraf Vekili sizi sınıyor</p>
          </div>
          <div className="flex items-center gap-3">
            <label className="flex items-center gap-2 text-xs text-slate-400 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={instantFeedback}
                onChange={(event) => setInstantFeedback(event.target.checked)}
                className="accent-gold-500"
              />
              Anlık Geri Bildirim
            </label>
            <SecondaryButton onClick={endSession} disabled={ending || !sessionId} className="!px-3 !py-1.5 !text-xs">
              {ending ? "Rapor hazırlanıyor…" : "Provayı Bitir"}
            </SecondaryButton>
          </div>
        </div>

        <div ref={scrollRef} className="flex-1 overflow-y-auto thin-scroll p-5 space-y-4">
          {messages.map((message, index) => (
            <Bubble key={index} message={message} showEvaluation={instantFeedback} />
          ))}
          {streamingText !== null && (
            <Bubble message={{ role: "ai", content: streamingText }} streaming />
          )}
          {busy && streamingText === null && (
            <div className="flex gap-1 items-center text-crimson-500 pl-2">
              <span className="typing-dot w-2 h-2 rounded-full bg-crimson-500" />
              <span className="typing-dot w-2 h-2 rounded-full bg-crimson-500" />
              <span className="typing-dot w-2 h-2 rounded-full bg-crimson-500" />
            </div>
          )}
        </div>

        <div className="border-t border-navy-700 p-4">
          <ErrorBox message={error} />
          {closed ? (
            <div className="text-center text-sm text-slate-400 py-2">
              Soru bankası tükendi. <button onClick={endSession} className="text-gold-400 underline">Provayı bitirip raporu alın.</button>
            </div>
          ) : (
            <div className="flex gap-3">
              <textarea
                value={answer}
                onChange={(event) => setAnswer(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    send();
                  }
                }}
                placeholder="Yanıtınızı yazın… (Enter: gönder, Shift+Enter: yeni satır)"
                rows={2}
                className="flex-1 bg-navy-800 border border-navy-600 rounded-md px-3 py-2 text-sm text-slate-100 resize-none focus:outline-none focus:border-gold-500"
                disabled={busy || !sessionId}
              />
              <PrimaryButton onClick={send} disabled={busy || !answer.trim()}>
                Gönder
              </PrimaryButton>
            </div>
          )}
        </div>
      </div>

      {/* sidebar: covered arguments checklist */}
      <aside className="bg-navy-900 border border-navy-700 rounded-xl p-4 overflow-y-auto thin-scroll">
        <h2 className="text-xs font-semibold text-gold-400 uppercase tracking-wider mb-3">
          Soru Bankası ({coveredIds.length}/{bank.length})
        </h2>
        <ul className="space-y-2">
          {bank.map((seed) => {
            const covered = coveredIds.includes(seed.id);
            return (
              <li
                key={seed.id}
                className={`rounded-lg border px-3 py-2 text-xs leading-snug ${
                  covered
                    ? "border-emerald-700 bg-emerald-950/30 text-slate-400 line-through decoration-emerald-600"
                    : "border-navy-600 bg-navy-800 text-slate-300"
                }`}
              >
                <span className="block text-[10px] uppercase tracking-wide mb-0.5 text-slate-500 no-underline">
                  {covered ? "✓ " : ""}
                  {KIND_LABELS[seed.kind]}
                </span>
                {seed.text.length > 110 ? seed.text.slice(0, 110) + "…" : seed.text}
              </li>
            );
          })}
        </ul>
      </aside>
    </div>
  );
}

function Bubble({ message, streaming = false, showEvaluation = false }) {
  const isAi = message.role === "ai";
  return (
    <div className={`flex ${isAi ? "justify-start" : "justify-end"}`}>
      <div className={`max-w-[85%] ${isAi ? "" : "text-right"}`}>
        <p className={`text-[10px] uppercase tracking-wider mb-1 ${isAi ? "text-crimson-500" : "text-slate-500"}`}>
          {isAi ? "Karşı Taraf Vekili" : "Siz"}
        </p>
        <div
          className={`inline-block text-left rounded-xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap ${
            isAi
              ? "bg-navy-800 border-l-[3px] border-crimson-500 text-slate-200"
              : "bg-navy-700 text-slate-100"
          }`}
        >
          {message.content}
          {streaming && <span className="inline-block w-1.5 h-4 bg-gold-400 ml-1 animate-pulse align-text-bottom" />}
        </div>

        {showEvaluation && message.evaluation && (
          <div className="mt-2 text-left bg-navy-800/70 border border-navy-600 rounded-lg p-3 text-xs space-y-1.5">
            <p className="text-gold-300 font-medium">
              Değerlendirme: {message.evaluation.answer_strength}/5
            </p>
            {message.evaluation.missed_points.length > 0 && (
              <ul className="text-slate-400 list-disc list-inside">
                {message.evaluation.missed_points.map((point, index) => (
                  <li key={index}>{point}</li>
                ))}
              </ul>
            )}
            {message.evaluation.better_response_hint && (
              <p className="text-emerald-300/80 italic">💡 {message.evaluation.better_response_hint}</p>
            )}
            {message.evaluation.suggested_articles.length > 0 && (
              <p>
                {message.evaluation.suggested_articles.map((article, index) => (
                  <ArticleCite key={index} kanun={article.kanun} maddeNo={article.madde_no} />
                ))}
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
