"use client";
import { ReactNode, useEffect, useState } from "react";
import { Ambient } from "./Ambient";
import { SOURCE_URL } from "@/lib/format";

export type Section = { id: string; title: string; icon: string };

/** Tracés d'icônes (24×24) : volontairement minimalistes. */
const ICONS: Record<string, ReactNode> = {
  grid: <><rect x="3" y="3" width="7" height="7" rx="2" /><rect x="14" y="3" width="7" height="7" rx="2" /><rect x="3" y="14" width="7" height="7" rx="2" /><rect x="14" y="14" width="7" height="7" rx="2" /></>,
  pulse: <polyline points="2 12 7 12 10 4 14 20 17 12 22 12" />,
  trend: <polyline points="3 17 9 11 13 15 21 6" />,
  bars: <><line x1="6" y1="20" x2="6" y2="11" /><line x1="12" y1="20" x2="12" y2="4" /><line x1="18" y1="20" x2="18" y2="14" /></>,
  table: <><rect x="3" y="4" width="18" height="16" rx="2" /><line x1="3" y1="10" x2="21" y2="10" /><line x1="9" y1="10" x2="9" y2="20" /></>,
  rings: <><circle cx="9" cy="12" r="6" /><circle cx="15" cy="12" r="6" /></>,
};

function Icon({ name }: { name: string }) {
  return (
    <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      {ICONS[name]}
    </svg>
  );
}

function useActiveSection(ids: string[]) {
  const [active, setActive] = useState(ids[0]);
  useEffect(() => {
    const io = new IntersectionObserver(
      (entries) => entries.forEach((e) => e.isIntersecting && setActive(e.target.id)),
      { rootMargin: "-35% 0px -55% 0px" },
    );
    ids.forEach((id) => { const el = document.getElementById(id); if (el) io.observe(el); });
    return () => io.disconnect();
  }, [ids]);
  return active;
}

function ThemeToggle() {
  const [theme, setTheme] = useState("dark");
  useEffect(() => setTheme(document.documentElement.dataset.theme ?? "dark"), []);
  const flip = () => {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.theme = next;
    setTheme(next);
  };
  return (
    <button onClick={flip} aria-label={theme === "dark" ? "Passer au thème clair" : "Passer au thème sombre"}
            className="lift glass grid h-10 w-10 place-items-center rounded-full text-ink" style={{ borderRadius: 9999 }}>
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
        {theme === "dark"
          ? <><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>
          : <path d="M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10z" />}
      </svg>
    </button>
  );
}

export function Shell({ sections, children }: { sections: Section[]; children: ReactNode }) {
  const active = useActiveSection(sections.map((s) => s.id));
  return (
    <>
      <Ambient />
      {/* Navigation : barre flottante à gauche (bureau) ou en haut (mobile) */}
      <nav className="fixed inset-x-3 top-3 z-20 lg:inset-y-4 lg:left-4 lg:right-auto lg:w-[15.5rem]" aria-label="Sections">
        <div className="glass flex items-center gap-1 p-2 lg:h-full lg:flex-col lg:items-stretch lg:gap-2 lg:p-4">
          <a href="#vue" className="hidden items-center gap-3 px-2 pb-4 pt-2 lg:flex">
            <span className="grid h-10 w-10 place-items-center rounded-2xl bg-accent text-lg font-bold text-[var(--bg)] display">Op</span>
            <span className="display text-lg font-semibold leading-tight">OPCVM<br /><span className="text-sm font-normal text-mute">Maroc · Spark</span></span>
          </a>
          <div className="flex flex-1 gap-1 overflow-x-auto lg:flex-none lg:flex-col">
            {sections.map((s) => (
              <a key={s.id} href={`#${s.id}`} aria-current={active === s.id ? "true" : undefined}
                 className={`flex shrink-0 items-center gap-3 rounded-2xl px-3 py-2.5 text-sm transition-colors ${active === s.id ? "glass-hi bg-[var(--glass-hi)] font-semibold text-ink" : "text-mute hover:text-ink"}`}>
                <Icon name={s.icon} /><span className="hidden sm:inline">{s.title}</span>
              </a>
            ))}
          </div>
          <div className="ml-auto flex items-center gap-2 lg:ml-0 lg:mt-auto lg:flex-col lg:items-stretch">
            <a href={SOURCE_URL} className="hidden rounded-2xl px-3 py-2 text-xs text-mute underline-offset-4 hover:text-ink hover:underline lg:block">
              Données AMMC sur data.gov.ma
            </a>
            <ThemeToggle />
          </div>
        </div>
      </nav>
      <main className="mx-auto max-w-6xl space-y-14 px-4 pb-24 pt-24 lg:ml-[17.5rem] lg:mr-6 lg:max-w-none lg:px-4 lg:pt-8 xl:mr-auto xl:max-w-5xl xl:pl-0">
        {children}
      </main>
    </>
  );
}
