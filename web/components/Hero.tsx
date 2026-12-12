"use client";
import { useMemo, useState } from "react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ErrorNote, Glass, Skeleton } from "./Glass";
import { useData } from "@/lib/data";
import { ago, day, mds, pct, pivot, year } from "@/lib/format";

type Mode = "abs" | "share";
const MODES: { id: Mode; label: string }[] = [{ id: "abs", label: "Montants" }, { id: "share", label: "Parts" }];

/** Rivière : actif net par catégorie. Survoler une semaine détaille la composition à droite. */
function River() {
  const { overview, categories, colorOf } = useData();
  const [mode, setMode] = useState<Mode>("abs");
  const [hover, setHover] = useState<string | null>(null);
  const [focus, setFocus] = useState<string | null>(null);
  const rows = useMemo(() => (overview ? pivot(overview.series, "net_assets") : []), [overview]);
  if (!overview) return <Skeleton className="h-[26rem]" />;

  const week = hover ?? overview.totals.at(-1)!.week;
  const row = rows.find((r) => r.week === week) ?? rows.at(-1)!;
  const parts = categories.map((c) => ({ c, v: Number(row[c] ?? 0) })).sort((a, b) => b.v - a.v);
  const total = parts.reduce((s, p) => s + p.v, 0);

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_17rem]">
      <Glass className="rise">
        <div className="mb-2 flex items-center justify-between gap-3">
          <p className="text-sm text-mute">Actif net par catégorie, semaine après semaine</p>
          <div className="glass flex p-1" style={{ borderRadius: 9999 }} role="group" aria-label="Affichage">
            {MODES.map((m) => (
              <button key={m.id} onClick={() => setMode(m.id)} aria-pressed={mode === m.id}
                      className={`rounded-full px-3 py-1 text-xs transition ${mode === m.id ? "bg-accent font-semibold text-[var(--bg)]" : "text-mute hover:text-ink"}`}>
                {m.label}
              </button>
            ))}
          </div>
        </div>
        <ResponsiveContainer width="100%" height={340}>
          <AreaChart data={rows} stackOffset={mode === "share" ? "expand" : "none"}
                     onMouseMove={(s) => { const l = (s as { activeLabel?: string | number }).activeLabel; if (l) setHover(String(l)); }}
                     onMouseLeave={() => setHover(null)}>
            <defs>
              {categories.map((c, i) => (
                <linearGradient key={c} id={`g-${i}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={colorOf(c)} stopOpacity={0.95} /><stop offset="100%" stopColor={colorOf(c)} stopOpacity={0.45} />
                </linearGradient>
              ))}
            </defs>
            <CartesianGrid vertical={false} stroke="var(--line)" />
            <XAxis dataKey="week" tickFormatter={year} minTickGap={70} tick={{ fill: "var(--mute)", fontSize: 12 }} axisLine={false} tickLine={false} />
            <YAxis width={64} tick={{ fill: "var(--mute)", fontSize: 12 }} axisLine={false} tickLine={false}
                   tickFormatter={(v) => (mode === "share" ? `${Math.round(v * 100)} %` : `${Math.round(v / 1e9)} Mds`)} />
            <Tooltip content={() => null} cursor={{ stroke: "var(--ink)", strokeOpacity: 0.5, strokeDasharray: "4 4" }} />
            {categories.map((c, i) => (
              <Area key={c} type="monotone" dataKey={c} stackId="1" stroke={colorOf(c)} strokeWidth={1.2}
                    fill={`url(#g-${i})`} fillOpacity={focus && focus !== c ? 0.15 : 1} strokeOpacity={focus && focus !== c ? 0.3 : 1} />
            ))}
          </AreaChart>
        </ResponsiveContainer>
      </Glass>

      <Glass className="rise flex flex-col" >
        <p className="text-sm text-mute">{day(week)}</p>
        <p className="display mt-1 text-3xl font-semibold">{mds(total)}</p>
        <ul className="mt-4 space-y-3" onMouseLeave={() => setFocus(null)}>
          {parts.map(({ c, v }) => (
            <li key={c} onMouseEnter={() => setFocus(c)} className="cursor-default">
              <div className="flex items-baseline justify-between gap-2 text-sm">
                <span className="flex items-center gap-2"><i className="h-2.5 w-2.5 rounded-full" style={{ background: colorOf(c) }} />{c}</span>
                <span className="text-mute">{(v / total * 100).toFixed(1).replace(".", ",")} %</span>
              </div>
              <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-[var(--line)]">
                <div className="h-full rounded-full transition-[width] duration-300" style={{ width: `${v / total * 100}%`, background: colorOf(c) }} />
              </div>
            </li>
          ))}
        </ul>
        <p className="mt-auto pt-4 text-xs text-mute">Survolez le graphique pour changer de semaine, une catégorie pour la mettre en avant.</p>
      </Glass>
    </div>
  );
}

/** Prévision de la semaine suivante : un bouton par catégorie, qui ouvre le détail plus bas. */
function NextWeek() {
  const { forecast, metrics, colorOf, select } = useData();
  if (!forecast || !metrics) return <Skeleton className="h-28" />;
  const s = metrics.regression.models[metrics.regression.main_model];
  const from = forecast.next_week[0]?.from_week;

  return (
    <Glass>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-xl font-semibold">Semaine suivante</h2>
        <p className="text-sm text-mute">Variation prévue de l'actif net après le {from ? day(from) : "…"}</p>
      </div>
      <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {forecast.next_week.map((n) => (
          <a key={n.category} href="#previsions" onClick={() => select(n.category)} className="lift glass block p-4" style={{ borderRadius: "1.1rem" }}>
            <span className="flex items-center gap-2 text-sm text-mute"><i className="h-2 w-2 rounded-full" style={{ background: colorOf(n.category) }} />{n.category}</span>
            <span className={`display mt-1 block whitespace-nowrap text-xl font-semibold sm:text-2xl ${n.predicted >= 0 ? "text-good" : "text-bad"}`}>
              {n.predicted >= 0 ? "↑" : "↓"} {pct(n.predicted)}
            </span>
          </a>
        ))}
      </div>
      <p className="mt-4 text-sm text-mute">
        Le sens de la variation est bien anticipé {(s.directional_acc * 100).toFixed(0)} % du temps sur la période de test :
        un signal d'alerte, pas une décision automatique.
      </p>
    </Glass>
  );
}

/** État de la mise à jour automatique : date des données, dernière vérification, vérification manuelle. */
function UpdateBadge() {
  const { update, checkNow } = useData();
  if (!update) return null;
  const running = update.state === "running";
  const failed = update.state === "error";
  return (
    <div className="glass inline-flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2.5 text-sm" style={{ borderRadius: 9999 }}>
      <span className="flex items-center gap-2">
        <i className={`h-2 w-2 rounded-full ${running ? "animate-pulse bg-accent" : failed ? "bg-bad" : "bg-good"}`} />
        {running ? update.message : failed ? "Mise à jour impossible" : update.data_through ? `Données à jour au ${day(update.data_through)}` : "Aucune donnée"}
      </span>
      {!running && update.last_check && (
        <span className="text-mute" title={failed ? update.message : undefined}>
          {failed ? update.message.slice(0, 60) : `${update.message} · vérifié ${ago(update.last_check)}`}
        </span>
      )}
      <button onClick={checkNow} disabled={running} className="lift rounded-full px-3 py-1 text-xs font-semibold text-accent disabled:opacity-40">
        Vérifier maintenant
      </button>
    </div>
  );
}

export function Hero() {
  const { overview, error } = useData();
  const first = overview?.totals[0];
  const last = overview?.totals.at(-1);
  return (
    <div className="space-y-6">
      <header className="max-w-2xl">
        <h1 className="text-4xl font-semibold leading-[1.05] sm:text-5xl">Où va l'argent des fonds marocains ?</h1>
        <p className="mt-4 text-lg text-mute">
          {first && last
            ? `${mds(last.total)} d'actifs gérés au ${day(last.week)}, soit ×${(last.total / first.total).toFixed(1).replace(".", ",")} depuis ${year(first.week)}. `
            : ""}
          Chaque semaine, Spark ingère les statistiques de l'AMMC et prévoit la suivante.
        </p>
        <div className="mt-5"><UpdateBadge /></div>
      </header>
      {error ? <ErrorNote message={error} /> : <><River /><NextWeek /></>}
    </div>
  );
}
