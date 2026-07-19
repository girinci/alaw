import { Link, NavLink } from "react-router-dom";

const DISCLAIMER =
  "ALaw bir hazırlık ve analiz aracıdır; hukuki tavsiye niteliği taşımaz. Nihai değerlendirme kullanıcının sorumluluğundadır.";

const navLinkClass = ({ isActive }) =>
  `px-3 py-2 rounded-md text-sm font-medium transition-colors ${
    isActive ? "text-gold-400" : "text-slate-300 hover:text-gold-300"
  }`;

export default function Layout({ children }) {
  return (
    <div className="min-h-screen flex flex-col">
      {/* Fixed legal disclaimer bar — required on every page */}
      <div className="bg-navy-800 border-b border-navy-600 text-center text-[11px] sm:text-xs text-slate-400 px-4 py-1.5">
        ⚖️ {DISCLAIMER}
      </div>

      <header className="sticky top-0 z-40 bg-navy-900/95 backdrop-blur border-b border-navy-700">
        <div className="max-w-6xl mx-auto px-4 flex items-center justify-between h-14">
          <Link to="/" className="flex items-baseline gap-1 group">
            <span className="text-2xl font-bold text-gold-400 [font-family:var(--font-serif-display)]">
              A
            </span>
            <span className="text-xl font-semibold text-slate-100 tracking-wide [font-family:var(--font-serif-display)]">
              Law
            </span>
            <span className="ml-2 hidden sm:inline text-[10px] uppercase tracking-widest text-slate-500 group-hover:text-slate-400">
              Hazırlık & Prova Asistanı
            </span>
          </Link>
          <nav className="flex items-center gap-1">
            <NavLink to="/cases" className={navLinkClass}>
              Dosyalarım
            </NavLink>
            <NavLink
              to="/cases/new"
              className="ml-2 px-4 py-2 rounded-md text-sm font-semibold bg-gold-500 text-navy-950 hover:bg-gold-400 transition-colors"
            >
              Yeni Dosya
            </NavLink>
          </nav>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 py-8">{children}</main>

      <footer className="border-t border-navy-700 bg-navy-900">
        <div className="max-w-6xl mx-auto px-4 py-6 text-xs text-slate-500 flex flex-col sm:flex-row justify-between gap-2">
          <span>ALaw — AI hazırlar, insan karar verir.</span>
          <span>{DISCLAIMER}</span>
        </div>
      </footer>
    </div>
  );
}
