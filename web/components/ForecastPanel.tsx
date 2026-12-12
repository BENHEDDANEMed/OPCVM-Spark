"use client";
import { useMemo, useState } from "react";
import { Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ErrorNote, Glass, GlassTip, Skeleton } from "./Glass";
import { useData } from "@/lib/data";
import { day, pct, RANGES } from "@/lib/format";

function Stat({ label, value, tone }: { label: string; value: string; tone?: string }) {
  return (
    <div className="glass glass-hi p-4" style={{ borderRadius: "1.1rem" }}>
      <p className="text-sm text-mute">{label}</p>
      <p className={`display mt-1 text-2xl font-semibold ${tone ?? ""}`}>{value}</p>
    </div>
  );
}

export function ForecastPanel() {
  const { forecast, metrics, selected, select, colorOf, error } = useData();
  const [range, setRange] = useState(1);
  const color = colorOf(selected);

  const rows = useMemo(() => {
    const all = forecast?.history.filter((h) => h.category === selected && h.split === "test") ?? [];
    const n = RANGES[range].weeks;
    return n ? all.slice(-n) : all;
  }, [forecast, selected, range]);

  if (error) return <ErrorNote message={error} />;
  if (!forecast || !metrics) return <Skeleton className="h-[26rem]" />;

  const hit = rows.length ? rows.filter((r) => Math.sign(r.actual) === Math.sign(r.predicted)).length / rows.length : 0;
  const next = forecast.next_week.find((n) => n.category === selected);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2" role="tablist" aria-label="Catégorie">
        {forecast.next_week.map((n) => (
          <button key={n.category} role="tab" aria-selected={selected === n.category} onClick={() => select(n.category)}
                  className={`flex items-center gap-2 rounded-full border px-4 py-2 text-sm transition ${selected === n.category ? "glass-hi border-transparent bg-[var(--glass-hi)] font-semibold" : "border-[var(--line)] text-mute hover:text-ink"}`}>
            <i className="h-2 w-2 rounded-full" style={{ background: colorOf(n.category) }} />{n.category}
          </button>
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-[1fr_15rem]">
        <Glass>
          <div className="mb-2 flex items-center justify-between gap-3">
            <p className="text-sm text-mute">Réel et prévu, sur des semaines que le modèle n'a jamais vues</p>
            <div className="glass flex p-1" style={{ borderRadius: 9999 }} role="group" aria-label="Période">
              {RANGES.map((r, i) => (
                <button key={r.label} onClick={() => setRange(i)} aria-pressed={range === i}
                        className={`rounded-full px-3 py-1 text-xs transition ${range === i ? "bg-accent font-semibold text-[var(--bg)]" : "text-mute hover:text-ink"}`}>{r.label}</button>
              ))}
            </div>
          </div>
          <ResponsiveContainer width="100%" height={320}>
            <ComposedChart data={rows}>
              <defs><linearGradient id="act" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={color} stopOpacity={0.4} /><stop offset="100%" stopColor={color} stopOpacity={0} /></linearGradient></defs>
              <CartesianGrid vertical={false} stroke="var(--line)" />
              <XAxis dataKey="week" tickFormatter={(w) => day(w).slice(0, -5)} minTickGap={50} tick={{ fill: "var(--mute)", fontSize: 12 }} axisLine={false} tickLine={false} />
              <YAxis width={54} tickFormatter={(v) => `${v} %`} tick={{ fill: "var(--mute)", fontSize: 12 }} axisLine={false} tickLine={false} />
              <ReferenceLine y={0} stroke="var(--mute)" strokeOpacity={0.5} />
              <Tooltip content={<GlassTip fmt={pct} head={day} />} cursor={{ stroke: "var(--ink)", strokeOpacity: 0.4 }} />
              <Area name="Réel" dataKey="actual" stroke={color} strokeWidth={2.2} fill="url(#act)" dot={false} />
              <Line name="Prévu" dataKey="predicted" stroke="var(--ink)" strokeWidth={1.8} strokeDasharray="5 4" dot={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </Glass>
        <div className="grid grid-cols-3 gap-3 lg:grid-cols-1">
          <Stat label="Semaine prochaine" value={next ? pct(next.predicted) : "—"} tone={next && next.predicted >= 0 ? "text-good" : "text-bad"} />
          <Stat label="Sens bien prévu" value={`${(hit * 100).toFixed(0)} %`} />
          <Stat label="Erreur type" value={`${(metrics.regression.rmse_by_category[selected] ?? 0).toFixed(2).replace(".", ",")} pt`} />
        </div>
      </div>
    </div>
  );
}
