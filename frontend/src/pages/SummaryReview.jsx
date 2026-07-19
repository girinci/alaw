// Human-in-the-loop gate: the auto-generated summary is shown as an
// editable form and must be approved before the analysis pipeline runs.

import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../lib/api.js";
import { PassageCite } from "../components/PassagePanel.jsx";
import { Card, ErrorBox, PrimaryButton, SecondaryButton, Spinner, WarningBadge } from "../components/ui.jsx";

const CASE_TYPES = [
  ["is_hukuku", "İş Hukuku"],
  ["borclar", "Borçlar"],
  ["tuketici", "Tüketici"],
  ["kira", "Kira"],
  ["aile", "Aile"],
  ["diger", "Diğer"],
];

export default function SummaryReview() {
  const { caseId } = useParams();
  const navigate = useNavigate();
  const [summary, setSummary] = useState(null);
  const [approved, setApproved] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    api
      .getSummary(caseId)
      .then((data) => {
        setSummary(data.summary);
        setApproved(data.approved);
      })
      .catch((requestError) => setError(requestError.message))
      .finally(() => setLoading(false));
  }, [caseId]);

  const update = (patch) => setSummary((previous) => ({ ...previous, ...patch }));

  const updateListItem = (key, index, patch) =>
    setSummary((previous) => ({
      ...previous,
      [key]: previous[key].map((item, itemIndex) =>
        itemIndex === index ? { ...item, ...patch } : item
      ),
    }));

  const removeListItem = (key, index) =>
    setSummary((previous) => ({
      ...previous,
      [key]: previous[key].filter((_, itemIndex) => itemIndex !== index),
    }));

  const save = async (approve) => {
    setSaving(true);
    setError(null);
    try {
      await api.updateSummary(caseId, { summary, approved: approve });
      setApproved(approve);
      if (approve) navigate(`/cases/${caseId}/prepare`);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <Spinner label="Özet yükleniyor — ilk üretim 1-2 dakika sürebilir…" />;
  if (error && !summary) return <ErrorBox message={error} />;

  const inputClass =
    "w-full bg-navy-800 border border-navy-600 rounded-md px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-gold-500";

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-100 [font-family:var(--font-serif-display)]">
          Özet İncelemesi
        </h1>
        {approved && (
          <span className="text-xs px-3 py-1 rounded-full bg-emerald-900/50 border border-emerald-700 text-emerald-300">
            ✓ Onaylandı
          </span>
        )}
      </div>
      <p className="text-sm text-slate-400">
        Yapay zekânın çıkardığı özeti kontrol edin, gerekiyorsa düzeltin. Analiz ancak sizin
        onayınızla başlar (insan denetimi ilkesi).
      </p>

      {summary.validation_warnings?.length > 0 && (
        <div className="bg-yellow-950/40 border border-yellow-800 rounded-lg p-4 space-y-1">
          {summary.validation_warnings.map((warning, index) => (
            <p key={index} className="text-xs text-yellow-300">
              ⚠️ {warning}
            </p>
          ))}
        </div>
      )}

      <Card title="Taraflar ve Uyuşmazlık">
        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Davacı</label>
            <input
              className={inputClass}
              value={summary.parties.davaci}
              onChange={(event) =>
                update({ parties: { ...summary.parties, davaci: event.target.value } })
              }
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Davalı</label>
            <input
              className={inputClass}
              value={summary.parties.davali}
              onChange={(event) =>
                update({ parties: { ...summary.parties, davali: event.target.value } })
              }
            />
          </div>
        </div>
        <label className="block text-xs text-slate-400 mt-4 mb-1">Uyuşmazlık konusu</label>
        <textarea
          className={`${inputClass} min-h-20`}
          value={summary.dispute_subject}
          onChange={(event) => update({ dispute_subject: event.target.value })}
        />
        <label className="block text-xs text-slate-400 mt-4 mb-1">Dava türü tahmini</label>
        <select
          className={inputClass}
          value={summary.case_type_prediction}
          onChange={(event) => update({ case_type_prediction: event.target.value })}
        >
          {CASE_TYPES.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </Card>

      <Card title="Talepler">
        {summary.claims.map((claim, index) => (
          <div key={index} className="flex gap-2 mb-2">
            <input
              className={inputClass}
              value={claim}
              onChange={(event) =>
                update({
                  claims: summary.claims.map((item, itemIndex) =>
                    itemIndex === index ? event.target.value : item
                  ),
                })
              }
            />
            <button
              onClick={() => update({ claims: summary.claims.filter((_, i) => i !== index) })}
              className="text-slate-500 hover:text-red-400 px-2"
            >
              ×
            </button>
          </div>
        ))}
        <SecondaryButton onClick={() => update({ claims: [...summary.claims, ""] })} className="mt-1 !px-3 !py-1.5 text-xs">
          + Talep ekle
        </SecondaryButton>
      </Card>

      <Card title="Olay Kronolojisi">
        {summary.event_chronology.map((item, index) => (
          <div key={index} className="flex gap-2 mb-2 items-center">
            <input
              className={`${inputClass} !w-32`}
              value={item.date}
              placeholder="GG.AA.YYYY"
              onChange={(event) => updateListItem("event_chronology", index, { date: event.target.value })}
            />
            <input
              className={inputClass}
              value={item.event}
              onChange={(event) => updateListItem("event_chronology", index, { event: event.target.value })}
            />
            {item.source_passage_id != null ? (
              <PassageCite passageId={item.source_passage_id} label="kaynak" />
            ) : (
              <WarningBadge>kaynaksız</WarningBadge>
            )}
            <button
              onClick={() => removeListItem("event_chronology", index)}
              className="text-slate-500 hover:text-red-400 px-2"
            >
              ×
            </button>
          </div>
        ))}
      </Card>

      <Card title="Kilit Deliller">
        {summary.key_evidence.map((item, index) => (
          <div key={index} className="flex gap-2 mb-2 items-center">
            <input
              className={inputClass}
              value={item.evidence}
              onChange={(event) => updateListItem("key_evidence", index, { evidence: event.target.value })}
            />
            {item.source_passage_id != null ? (
              <PassageCite passageId={item.source_passage_id} label="kaynak" />
            ) : (
              <WarningBadge>kaynaksız</WarningBadge>
            )}
            <button
              onClick={() => removeListItem("key_evidence", index)}
              className="text-slate-500 hover:text-red-400 px-2"
            >
              ×
            </button>
          </div>
        ))}
      </Card>

      <ErrorBox message={error} />

      <div className="flex justify-end gap-3 pb-4">
        <SecondaryButton onClick={() => save(false)} disabled={saving}>
          Taslak Olarak Kaydet
        </SecondaryButton>
        <PrimaryButton onClick={() => save(true)} disabled={saving}>
          {saving ? "Kaydediliyor…" : "Onayla ve Analize Başla →"}
        </PrimaryButton>
      </div>
    </div>
  );
}
