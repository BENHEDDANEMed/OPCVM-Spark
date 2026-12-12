"use client";
import { ErrorNote, Glass, Skeleton } from "./Glass";
import { useData } from "@/lib/data";
import { humanize } from "@/lib/labels";

function Bar({ value, max, color, glow }: { value: number; max: number; color: string; glow?: boolean }) {
  return (
    <div className="h-2 overflow-hidden rounded-full bg-[var(--line)]">
      <div className="h-full rounded-full transition-[width] duration-700"
           style={{ width: `${(value / max) * 100}%`, background: color, boxShadow: glow ? `0 0 12px ${color}` : undefined }} />
    </div>
  );
}

export function ModelsPanel() {
  const { metrics, error } = useData();
  if (error) return <ErrorNote message={error} />;
  if (!metrics) return <Skeleton className="h-96" />;

  const r = metrics.regression;
  const entries = Object.entries(r.models);
  const maxRmse = Math.max(...entries.map(([, s]) => s.rmse));
  const maxImp = Math.max(...r.importances.map(([, v]) => v));

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Glass>
        <h3 className="text-lg font-semibold">Quel modèle se trompe le moins ?</h3>
        <p className="mt-1 text-sm text-mute">Erreur type (RMSE) sur {r.n_test} observations après le {r.cutoff}. Plus la barre est courte, mieux c'est.</p>
        <ul className="mt-5 space-y-4">
          {entries.map(([name, s]) => {
            const main = name === r.main_model;
            return (
              <li key={name}>
                <div className="flex items-baseline justify-between gap-3 text-sm">
                  <span className={main ? "font-semibold" : "text-mute"}>{name}{main && " · modèle servi"}</span>
                  <span className="text-xs text-mute">R² {s.r2.toFixed(2).replace(".", ",")} · sens {(s.directional_acc * 100).toFixed(0)} %</span>
                </div>
                <div className="mt-1.5 flex items-center gap-3">
                  <div className="flex-1"><Bar value={s.rmse} max={maxRmse} color={main ? "var(--accent)" : "var(--mute)"} glow={main} /></div>
                  <span className="w-12 text-right text-sm font-medium">{s.rmse.toFixed(2).replace(".", ",")}</span>
                </div>
              </li>
            );
          })}
        </ul>
      </Glass>
      <Glass>
        <h3 className="text-lg font-semibold">Sur quoi s'appuie la prévision ?</h3>
        <p className="mt-1 text-sm text-mute">Poids de chaque variable dans le modèle servi.</p>
        <ul className="mt-5 space-y-3.5">
          {r.importances.map(([name, v]) => (
            <li key={name}>
              <div className="flex justify-between text-sm"><span>{humanize(name)}</span><span className="text-mute">{(v * 100).toFixed(1).replace(".", ",")} %</span></div>
              <div className="mt-1.5"><Bar value={v} max={maxImp} color="var(--accent)" /></div>
            </li>
          ))}
        </ul>
      </Glass>
    </div>
  );
}
