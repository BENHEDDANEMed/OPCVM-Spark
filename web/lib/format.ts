/** Teintes des catégories, attribuées par position (aucune catégorie codée en dur). */
export const PALETTE = ["#4f8cff", "#35d0a5", "#f2b84b", "#f0657a", "#a48bff", "#4dd0e1", "#ff9f6b"];
export const SOURCE_URL = "https://data.gov.ma/data/fr/dataset/stat-hebdo-opcvm-2025";
export const RANGES = [{ label: "3 mois", weeks: 13 }, { label: "6 mois", weeks: 26 }, { label: "Tout", weeks: 0 }];

export const mds = (n: number) => `${(n / 1e9).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} Mds DH`;
export const pct = (n: number, digits = 2) => `${n > 0 ? "+" : ""}${n.toFixed(digits).replace(".", ",")} %`;
export const day = (iso: string) => new Date(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" });
export const year = (iso: string) => iso.slice(0, 4);

/** [{week, category, v}] -> [{week, cat1: v, cat2: v, ...}] pour Recharts. */
export function pivot<T extends { week: string; category: string }>(rows: T[], value: keyof T) {
  const byWeek = new Map<string, Record<string, string | number>>();
  for (const r of rows) {
    const row = byWeek.get(r.week) ?? { week: r.week };
    row[r.category] = r[value] as number;
    byWeek.set(r.week, row);
  }
  return [...byWeek.values()];
}

/** « il y a 5 min » à partir d'une date ISO. */
export function ago(iso: string): string {
  const min = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (min < 1) return "à l'instant";
  return min < 60 ? `il y a ${min} min` : `il y a ${Math.round(min / 60)} h`;
}
