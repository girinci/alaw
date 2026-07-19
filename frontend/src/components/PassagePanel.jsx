// Slide-in panel showing the exact source passage of a document citation.
// Any component can call openPassage(passageId) via context.

import { createContext, useCallback, useContext, useState } from "react";
import { api } from "../lib/api.js";

const PassagePanelContext = createContext({ openPassage: () => {} });

export function usePassagePanel() {
  return useContext(PassagePanelContext);
}

export function PassagePanelProvider({ children }) {
  const [state, setState] = useState({ open: false, loading: false, passage: null, error: null });

  const openPassage = useCallback(async (passageId) => {
    setState({ open: true, loading: true, passage: null, error: null });
    try {
      const passage = await api.getPassage(passageId);
      setState({ open: true, loading: false, passage, error: null });
    } catch (error) {
      setState({ open: true, loading: false, passage: null, error: error.message });
    }
  }, []);

  const close = useCallback(
    () => setState((previous) => ({ ...previous, open: false })),
    []
  );

  return (
    <PassagePanelContext.Provider value={{ openPassage }}>
      {children}

      {/* backdrop */}
      {state.open && (
        <div
          className="fixed inset-0 bg-black/50 z-40"
          onClick={close}
          aria-hidden="true"
        />
      )}

      {/* slide-in panel */}
      <aside
        className={`fixed top-0 right-0 h-full w-full sm:w-[430px] z-50 bg-navy-900 border-l border-navy-600 shadow-2xl transform transition-transform duration-300 ${
          state.open ? "translate-x-0" : "translate-x-full"
        }`}
        aria-label="Kaynak pasaj paneli"
      >
        <div className="flex items-center justify-between px-5 h-14 border-b border-navy-700">
          <h3 className="text-sm font-semibold text-gold-400 uppercase tracking-wider">
            Kaynak Pasaj
          </h3>
          <button
            onClick={close}
            className="text-slate-400 hover:text-slate-200 text-xl leading-none px-2"
            aria-label="Kapat"
          >
            ×
          </button>
        </div>
        <div className="p-5 overflow-y-auto h-[calc(100%-3.5rem)] thin-scroll">
          {state.loading && <p className="text-slate-400 text-sm">Pasaj yükleniyor…</p>}
          {state.error && <p className="text-red-400 text-sm">{state.error}</p>}
          {state.passage && (
            <>
              <div className="mb-4 text-xs text-slate-400 flex flex-wrap gap-x-3 gap-y-1">
                <span className="text-gold-300 font-medium">{state.passage.file_name}</span>
                <span>Sayfa {state.passage.page_number}</span>
                <span>Pasaj #{state.passage.id}</span>
              </div>
              <blockquote className="text-sm leading-relaxed text-slate-200 bg-navy-800 border-l-2 border-gold-500 rounded-r-md p-4 whitespace-pre-wrap">
                {state.passage.text}
              </blockquote>
            </>
          )}
        </div>
      </aside>
    </PassagePanelContext.Provider>
  );
}

/** Inline clickable document-citation chip: [dosya.pdf, s.2] */
export function PassageCite({ passageId, label }) {
  const { openPassage } = usePassagePanel();
  if (passageId == null) return null;
  return (
    <button
      onClick={() => openPassage(passageId)}
      title="Kaynak pasajı görüntüle"
      className="inline-flex items-center gap-1 mx-0.5 px-1.5 py-0.5 rounded bg-navy-700 hover:bg-navy-600 text-[11px] text-gold-300 border border-navy-600 align-middle transition-colors"
    >
      📄 {label || `pasaj #${passageId}`}
    </button>
  );
}
