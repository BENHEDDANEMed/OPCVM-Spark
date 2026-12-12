"use client";
import { useData } from "@/lib/data";

/** Fond du site : un halo par catégorie, dont la taille suit son poids réel dans l'actif net total. */
export function Ambient() {
  const { overview, categories, colorOf } = useData();
  const last = overview?.totals.at(-1)?.week;
  const latest = overview?.series.filter((p) => p.week === last) ?? [];
  const total = latest.reduce((s, p) => s + p.net_assets, 0) || 1;

  return (
    <div className="pointer-events-none fixed inset-0 -z-10 overflow-hidden" aria-hidden>
      {categories.map((c, i) => {
        const share = (latest.find((p) => p.category === c)?.net_assets ?? total / categories.length) / total;
        const size = 22 + Math.sqrt(share) * 55;                         // vw
        return (
          <span key={c} className="orb" style={{
            width: `${size}vw`, height: `${size}vw`, background: colorOf(c),
            left: `${(i * 37) % 80 - 5}vw`, top: `${(i * 53) % 70 - 10}vh`,
            animationDelay: `${-i * 6}s`, animationDuration: `${32 + i * 5}s`,
          }} />
        );
      })}
    </div>
  );
}
