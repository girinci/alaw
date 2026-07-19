// Small shared UI primitives.

export function Card({ title, children, className = "" }) {
  return (
    <section className={`bg-navy-900 border border-navy-700 rounded-xl p-5 ${className}`}>
      {title && (
        <h3 className="text-sm font-semibold text-gold-400 uppercase tracking-wider mb-4">
          {title}
        </h3>
      )}
      {children}
    </section>
  );
}

export function Spinner({ label = "Yükleniyor…" }) {
  return (
    <div className="flex items-center gap-3 text-slate-400 text-sm py-8 justify-center">
      <span className="inline-block w-5 h-5 border-2 border-navy-500 border-t-gold-400 rounded-full animate-spin" />
      {label}
    </div>
  );
}

export function ErrorBox({ message }) {
  if (!message) return null;
  return (
    <div className="bg-red-950/50 border border-red-800 text-red-300 text-sm rounded-lg px-4 py-3 my-4">
      {message}
    </div>
  );
}

export function WarningBadge({ children = "doğrulanamadı" }) {
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-yellow-900/40 border border-yellow-700 text-yellow-300 text-[11px]">
      ⚠️ {children}
    </span>
  );
}

/** 1-5 strength rating rendered as gavel dots. */
export function StrengthDots({ value, max = 5 }) {
  return (
    <span className="inline-flex items-center gap-0.5" title={`Güç: ${value}/${max}`}>
      {Array.from({ length: max }, (_, index) => (
        <span
          key={index}
          className={`w-2 h-2 rounded-full ${
            index < value ? "bg-crimson-500" : "bg-navy-600"
          }`}
        />
      ))}
    </span>
  );
}

export function PrimaryButton({ children, className = "", ...props }) {
  return (
    <button
      className={`px-5 py-2.5 rounded-md font-semibold text-sm bg-gold-500 text-navy-950 hover:bg-gold-400 disabled:opacity-40 disabled:cursor-not-allowed transition-colors ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export function SecondaryButton({ children, className = "", ...props }) {
  return (
    <button
      className={`px-5 py-2.5 rounded-md font-medium text-sm border border-navy-500 text-slate-200 hover:border-gold-500 hover:text-gold-300 disabled:opacity-40 disabled:cursor-not-allowed transition-colors ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
