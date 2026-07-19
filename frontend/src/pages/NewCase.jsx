import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api.js";
import { Card, ErrorBox, PrimaryButton } from "../components/ui.jsx";

const DOCUMENT_TYPES = [
  ["dilekce", "Dava Dilekçesi"],
  ["cevap_dilekcesi", "Cevap Dilekçesi"],
  ["sozlesme", "Sözleşme"],
  ["delil", "Delil"],
  ["bilirkisi_raporu", "Bilirkişi Raporu"],
  ["tanik_beyani", "Tanık Beyanı"],
  ["diger", "Diğer"],
];

const MAX_FILE_MB = 20;

export default function NewCase() {
  const navigate = useNavigate();
  const fileInput = useRef(null);
  const [title, setTitle] = useState("");
  const [party, setParty] = useState("davaci");
  const [entries, setEntries] = useState([]); // [{file, type}]
  const [dragOver, setDragOver] = useState(false);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [progressLabel, setProgressLabel] = useState("");

  const addFiles = (fileList) => {
    setError(null);
    const additions = [];
    for (const file of fileList) {
      if (!file.name.toLowerCase().endsWith(".pdf")) {
        setError(`Yalnızca PDF yüklenebilir: ${file.name}`);
        continue;
      }
      if (file.size > MAX_FILE_MB * 1024 * 1024) {
        setError(`${file.name} ${MAX_FILE_MB}MB sınırını aşıyor.`);
        continue;
      }
      additions.push({ file, type: "diger" });
    }
    setEntries((previous) => [...previous, ...additions]);
  };

  const submit = async () => {
    if (!title.trim()) return setError("Dosya başlığı girin.");
    if (entries.length === 0) return setError("En az bir PDF belge yükleyin.");
    setBusy(true);
    setError(null);
    try {
      setProgressLabel("Dosya oluşturuluyor…");
      const newCase = await api.createCase({ title: title.trim(), represented_party: party });
      setProgressLabel("Belgeler yükleniyor ve pasajlara bölünüyor…");
      await api.uploadDocuments(
        newCase.id,
        entries.map((entry) => entry.file),
        entries.map((entry) => entry.type)
      );
      setProgressLabel("Özet çıkarılıyor (map-reduce)… Bu işlem 1-2 dakika sürebilir.");
      await api.getSummary(newCase.id); // triggers generation
      navigate(`/cases/${newCase.id}/summary`);
    } catch (requestError) {
      setError(requestError.message);
      setBusy(false);
      setProgressLabel("");
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <h1 className="text-2xl font-semibold text-slate-100 [font-family:var(--font-serif-display)]">
        Yeni Dosya
      </h1>

      <Card title="Dosya Bilgileri">
        <label className="block text-sm text-slate-300 mb-1">Dosya başlığı</label>
        <input
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          placeholder="Örn. Yılmaz / Örnek Tekstil — işçilik alacakları"
          className="w-full bg-navy-800 border border-navy-600 rounded-md px-3 py-2 text-sm text-slate-100 focus:outline-none focus:border-gold-500"
        />

        <label className="block text-sm text-slate-300 mt-5 mb-2">
          Hangi tarafı temsil ediyorsunuz? (tüm analiz bu perspektiften yapılır)
        </label>
        <div className="flex gap-3">
          {[
            ["davaci", "Davacı"],
            ["davali", "Davalı"],
          ].map(([value, label]) => (
            <button
              key={value}
              onClick={() => setParty(value)}
              className={`px-5 py-2 rounded-md text-sm font-medium border transition-colors ${
                party === value
                  ? "bg-gold-500 text-navy-950 border-gold-500"
                  : "border-navy-500 text-slate-300 hover:border-gold-500"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </Card>

      <Card title="Belgeler">
        <div
          onDragOver={(event) => {
            event.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragOver(false);
            addFiles(event.dataTransfer.files);
          }}
          onClick={() => fileInput.current?.click()}
          className={`border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-colors ${
            dragOver ? "border-gold-400 bg-navy-800" : "border-navy-600 hover:border-navy-500"
          }`}
        >
          <p className="text-slate-300 text-sm">
            PDF belgeleri buraya sürükleyin veya <span className="text-gold-400">tıklayın</span>
          </p>
          <p className="text-xs text-slate-500 mt-2">Belge başına en fazla {MAX_FILE_MB}MB · yalnızca PDF</p>
          <input
            ref={fileInput}
            type="file"
            accept="application/pdf"
            multiple
            className="hidden"
            onChange={(event) => {
              addFiles(event.target.files);
              event.target.value = "";
            }}
          />
        </div>

        {entries.length > 0 && (
          <ul className="mt-5 space-y-3">
            {entries.map((entry, index) => (
              <li
                key={`${entry.file.name}-${index}`}
                className="flex items-center gap-3 bg-navy-800 border border-navy-700 rounded-lg px-4 py-3"
              >
                <span className="text-lg">📄</span>
                <div className="flex-1 min-w-0">
                  <p className="text-sm text-slate-200 truncate">{entry.file.name}</p>
                  <p className="text-xs text-slate-500">
                    {(entry.file.size / 1024 / 1024).toFixed(2)} MB
                  </p>
                </div>
                <select
                  value={entry.type}
                  onChange={(event) =>
                    setEntries((previous) =>
                      previous.map((item, itemIndex) =>
                        itemIndex === index ? { ...item, type: event.target.value } : item
                      )
                    )
                  }
                  className="bg-navy-900 border border-navy-600 rounded-md px-2 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-gold-500"
                >
                  {DOCUMENT_TYPES.map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
                <button
                  onClick={() =>
                    setEntries((previous) => previous.filter((_, itemIndex) => itemIndex !== index))
                  }
                  className="text-slate-500 hover:text-red-400 px-1"
                  aria-label="Belgeyi kaldır"
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <ErrorBox message={error} />

      <div className="flex justify-end items-center gap-4">
        {busy && <span className="text-sm text-slate-400">{progressLabel}</span>}
        <PrimaryButton onClick={submit} disabled={busy}>
          {busy ? "İşleniyor…" : "Özeti Çıkar"}
        </PrimaryButton>
      </div>
    </div>
  );
}
