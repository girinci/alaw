// Legislation citation like [TBK m.112]: hovering shows the article text
// in a popover (fetched once and cached). Unverified citations render a
// yellow warning badge instead of the popover trigger styling.

import { useRef, useState } from "react";
import { api } from "../lib/api.js";

const articleCache = new Map();

export default function ArticleCite({ kanun, maddeNo, unverified = false }) {
  const [popover, setPopover] = useState(null); // null | "loading" | {text,...} | {error}
  const hideTimer = useRef(null);

  const cacheKey = `${kanun}|${maddeNo}`;

  const show = async () => {
    clearTimeout(hideTimer.current);
    if (articleCache.has(cacheKey)) {
      setPopover(articleCache.get(cacheKey));
      return;
    }
    setPopover("loading");
    try {
      const article = await api.getArticle(kanun, maddeNo);
      articleCache.set(cacheKey, article);
      setPopover(article);
    } catch {
      const fallback = { error: "Madde metni mevzuat veritabanında bulunamadı." };
      articleCache.set(cacheKey, fallback);
      setPopover(fallback);
    }
  };

  const hide = () => {
    hideTimer.current = setTimeout(() => setPopover(null), 150);
  };

  if (!maddeNo) return null;

  return (
    <span className="relative inline-block" onMouseEnter={show} onMouseLeave={hide}>
      <span
        className={`inline-flex items-center gap-1 mx-0.5 px-1.5 py-0.5 rounded text-[11px] border align-middle cursor-help ${
          unverified
            ? "bg-yellow-900/40 text-yellow-300 border-yellow-700"
            : "bg-navy-700 text-gold-300 border-navy-600 hover:bg-navy-600"
        }`}
      >
        §, {kanun} m.{maddeNo}
        {unverified && <span title="Doğrulanamadı">⚠️</span>}
      </span>

      {popover && (
        <span
          className="absolute z-50 left-0 top-full mt-1 w-80 max-w-[80vw] block bg-navy-800 border border-navy-500 rounded-lg shadow-xl p-3 text-xs leading-relaxed text-slate-200"
          onMouseEnter={() => clearTimeout(hideTimer.current)}
          onMouseLeave={hide}
        >
          {unverified && (
            <span className="block mb-2 text-yellow-300 font-medium">
              ⚠️ Doğrulanamadı: bu atıf RAG ile getirilen maddeler arasında yer almıyor.
            </span>
          )}
          {popover === "loading" && <span className="text-slate-400">Yükleniyor…</span>}
          {popover?.error && <span className="text-slate-400">{popover.error}</span>}
          {popover?.text && (
            <>
              <span className="block font-semibold text-gold-300 mb-1">
                {popover.kanun_adi} ({popover.kanun_no}) — Madde {popover.madde_no}
              </span>
              <span className="block max-h-48 overflow-y-auto thin-scroll">{popover.text}</span>
            </>
          )}
        </span>
      )}
    </span>
  );
}
