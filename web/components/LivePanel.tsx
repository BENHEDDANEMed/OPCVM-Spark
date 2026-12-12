"use client";
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Glass, GlassTip } from "./Glass";
import { post, useApi } from "@/lib/api";
import { useData } from "@/lib/data";
import { day, mds, pct } from "@/lib/format";
import type { StreamStatus } from "@/lib/types";

const POLL_MS = 1000;

export function LivePanel() {
  const { data } = useApi<StreamStatus>("/api/stream/status", POLL_MS);
  const { colorOf } = useData();
  const running = data?.state === "running";
  const done = data?.state === "done";
  const progress = data ? (data.ingested / data.expected) * 100 : 0;
  const lastPoint = data?.points.at(-1);
  const evals = data?.evaluations ?? [];
  const hits = evals.reduce((s, e) => s + e.hits, 0);
  const total = evals.reduce((s, e) => s + e.n, 0);

  return (
    <div className="space-y-4">
      <Glass>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="flex items-center gap-2 text-sm text-mute">
              <i className={`h-2 w-2 rounded-full ${running ? "animate-pulse bg-good" : "bg-[var(--mute)]"}`} />
              {running ? "Flux en cours" : done ? "Flux terminé" : "Flux à l'arrêt"}
            </p>
            <p className="display mt-1 text-3xl font-semibold">
              {data ? data.ingested : 0}<span className="text-xl text-mute"> / {data?.expected ?? "…"} semaines</span>
            </p>
            {lastPoint && <p className="text-sm text-mute">Dernière semaine reçue : {day(lastPoint.week)} · {mds(lastPoint.total)}</p>}
          </div>
          <button onClick={() => post("/api/stream/start")} disabled={running}
                  className="lift rounded-full bg-accent px-6 py-3 text-sm font-semibold text-[var(--bg)] disabled:opacity-50">
            {running ? "Ingestion Spark…" : done ? "Rejouer le flux" : "Lancer le flux"}
          </button>
        </div>
        <div className="my-5 h-1.5 overflow-hidden rounded-full bg-[var(--line)]">
          <div className="h-full rounded-full bg-accent transition-[width] duration-700" style={{ width: `${progress}%`, boxShadow: "0 0 14px var(--accent)" }} />
        </div>
        <ResponsiveContainer width="100%" height={180}>
          <AreaChart data={data?.points ?? []}>
            <defs><linearGradient id="live" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="var(--accent)" stopOpacity={0.5} /><stop offset="100%" stopColor="var(--accent)" stopOpacity={0} /></linearGradient></defs>
            <XAxis dataKey="week" tickFormatter={(w) => day(w).slice(0, -5)} minTickGap={40} tick={{ fill: "var(--mute)", fontSize: 12 }} axisLine={false} tickLine={false} />
            <YAxis hide domain={["auto", "auto"]} />
            <Tooltip content={<GlassTip fmt={mds} head={day} />} />
            <Area name="Actif net" type="monotone" dataKey="total" stroke="var(--accent)" strokeWidth={2} fill="url(#live)" isAnimationActive={false} />
          </AreaChart>
        </ResponsiveContainer>
      </Glass>

      <Glass>
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h3 className="text-lg font-semibold">Prévision recalculée à chaque semaine reçue</h3>
          <p className="text-sm text-mute">
            {data?.forecast ? `Après la semaine du ${day(data.forecast.from_week)}, pour la suivante` : "Lancez le flux pour la voir apparaître"}
          </p>
        </div>
        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {(data?.forecast?.predictions ?? []).map((p) => (
            <div key={`${p.category}-${data?.forecast?.from_week}`} className="flash glass glass-hi p-4" style={{ borderRadius: "1.1rem" }}>
              <span className="flex items-center gap-2 text-sm text-mute"><i className="h-2 w-2 rounded-full" style={{ background: colorOf(p.category) }} />{p.category}</span>
              <span className={`display mt-1 block whitespace-nowrap text-xl font-semibold sm:text-2xl ${p.predicted >= 0 ? "text-good" : "text-bad"}`}>
                {p.predicted >= 0 ? "↑" : "↓"} {pct(p.predicted)}
              </span>
            </div>
          ))}
        </div>
        {evals.length > 0 && (
          <div className="mt-5 flex flex-wrap items-center gap-x-6 gap-y-3 text-sm">
            <p>
              <span className="display text-2xl font-semibold">{hits} / {total}</span>
              <span className="ml-2 text-mute">sens bien prévu une fois la semaine connue ({((hits / total) * 100).toFixed(0)} %)</span>
            </p>
            <div className="flex items-end gap-1" aria-label="Réussite par semaine">
              {evals.map((e) => (
                <span key={e.week} title={`${day(e.week)} : ${e.hits}/${e.n}`} className="w-3 rounded-sm"
                      style={{ height: `${8 + (e.hits / e.n) * 22}px`, background: e.hits / e.n >= 0.5 ? "var(--good)" : "var(--bad)" }} />
              ))}
            </div>
          </div>
        )}
      </Glass>
    </div>
  );
}
