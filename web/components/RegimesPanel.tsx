"use client";
import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { ErrorNote, Glass, GlassTip, Skeleton } from "./Glass";
import { useData } from "@/lib/data";
import { day, PALETTE } from "@/lib/format";

export function RegimesPanel() {
  const { regimes, metrics, error } = useData();
  if (error) return <ErrorNote message={error} />;
  if (!regimes || !metrics) return <Skeleton className="h-80" />;

  const { regimes: profiles, categories } = metrics.clustering;
  const dated = regimes.map((d) => ({ ...d, t: new Date(d.week).getTime() }));
  const maxAbs = Math.max(...profiles.flatMap((p) => categories.map((c) => Math.abs(p[c]))));

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Glass>
        <h3 className="text-lg font-semibold">Trois façons d'évoluer pour le marché</h3>
        <p className="mt-1 text-sm text-mute">Chaque point est une semaine, rangée selon le comportement simultané des catégories (KMeans).</p>
        <ResponsiveContainer width="100%" height={240}>
          <ScatterChart margin={{ top: 16 }}>
            <CartesianGrid stroke="var(--line)" />
            <XAxis type="number" dataKey="t" domain={["dataMin", "dataMax"]} tickFormatter={(t) => String(new Date(t).getFullYear())} tick={{ fill: "var(--mute)", fontSize: 12 }} axisLine={false} tickLine={false} />
            <YAxis type="number" dataKey="regime" ticks={profiles.map((p) => p.regime)} allowDecimals={false} width={30} tick={{ fill: "var(--mute)", fontSize: 12 }} axisLine={false} tickLine={false} />
            <ZAxis range={[36, 36]} />
            <Tooltip content={<GlassTip head={(l) => day(new Date(Number(l)).toISOString())} />} />
            {profiles.map((p) => (
              <Scatter key={p.regime} name={`Régime ${p.regime}`} fill={PALETTE[p.regime % PALETTE.length]} fillOpacity={0.8}
                       data={dated.filter((d) => d.regime === p.regime)} />
            ))}
          </ScatterChart>
        </ResponsiveContainer>
      </Glass>
      <Glass>
        <h3 className="text-lg font-semibold">Ce que fait chaque catégorie dans chaque régime</h3>
        <p className="mt-1 text-sm text-mute">Variation hebdomadaire moyenne, en %. Vert : entrées, rose : sorties.</p>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[26rem] border-separate border-spacing-1 text-sm">
            <thead>
              <tr className="text-left text-xs text-mute">
                <th className="font-normal">Régime</th>{categories.map((c) => <th key={c} className="px-1 font-normal">{c}</th>)}
              </tr>
            </thead>
            <tbody>
              {profiles.map((p) => (
                <tr key={p.regime}>
                  <td className="whitespace-nowrap pr-2 font-semibold" style={{ color: PALETTE[p.regime % PALETTE.length] }}>#{p.regime} · {p.weeks} sem.</td>
                  {categories.map((c) => {
                    const v = p[c];
                    return (
                      <td key={c} className="rounded-lg px-2 py-2 text-center font-medium"
                          style={{ background: `color-mix(in srgb, var(${v >= 0 ? "--good" : "--bad"}) ${Math.round((Math.abs(v) / maxAbs) * 55)}%, transparent)` }}>
                        {v.toFixed(1).replace(".", ",")}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Glass>
    </div>
  );
}
