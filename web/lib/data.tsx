"use client";
import { createContext, ReactNode, useContext, useMemo, useState } from "react";
import { post, useApi } from "./api";
import { PALETTE } from "./format";
import type { Forecast, Metrics, Overview, Regime, UpdateStatus } from "./types";

type Data = {
  overview: Overview | null; forecast: Forecast | null; metrics: Metrics | null; regimes: Regime[] | null;
  error: string | null; categories: string[]; colorOf: (c: string) => string;
  selected: string; select: (c: string) => void;
  update: UpdateStatus | null; checkNow: () => void;
};
const Ctx = createContext<Data | null>(null);
const UPDATE_POLL_MS = 5000;

/** Charge les quatre routes une seule fois et partage catégories, couleurs et catégorie choisie. */
export function DataProvider({ children }: { children: ReactNode }) {
  const u = useApi<UpdateStatus>("/api/update/status", UPDATE_POLL_MS);
  const v = u.data?.version ?? 0;                      // +1 à chaque mise à jour : tout est rechargé
  const o = useApi<Overview>("/api/overview", 0, v);
  const f = useApi<Forecast>("/api/forecast", 0, v);
  const m = useApi<Metrics>("/api/metrics", 0, v);
  const r = useApi<Regime[]>("/api/regimes", 0, v);
  const [picked, select] = useState<string | null>(null);

  const categories = useMemo(() => [...new Set(o.data?.series.map((p) => p.category) ?? [])].sort(), [o.data]);
  const value: Data = {
    overview: o.data, forecast: f.data, metrics: m.data, regimes: r.data,
    error: o.error ?? f.error ?? m.error ?? r.error, categories,
    colorOf: (c) => PALETTE[Math.max(0, categories.indexOf(c)) % PALETTE.length],
    selected: picked ?? f.data?.next_week[0]?.category ?? "", select,
    update: u.data, checkNow: () => { post("/api/update"); },
  };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useData = () => {
  const d = useContext(Ctx);
  if (!d) throw new Error("useData doit être utilisé dans <DataProvider>");
  return d;
};
