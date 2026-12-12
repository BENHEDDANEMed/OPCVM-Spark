import { ReactNode } from "react";

export function Glass({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`glass p-5 sm:p-6 ${className}`}>{children}</div>;
}

export function Skeleton({ className = "h-64" }: { className?: string }) {
  return <div className={`skeleton ${className}`} aria-busy="true" aria-label="Chargement" />;
}

export function ErrorNote({ message }: { message: string }) {
  return (
    <Glass className="text-sm">
      <p className="font-medium text-bad">Résultats indisponibles</p>
      <p className="mt-1 text-mute">{message}. Redémarrez l'API après chaque exécution du pipeline (voir README).</p>
    </Glass>
  );
}

type TipProps = {
  active?: boolean; label?: string | number;
  payload?: { dataKey?: string | number; name?: string; value?: number; color?: string }[];
  fmt?: (v: number) => string; head?: (l: string) => string;
};

/** Infobulle des graphiques, au même style verre que le reste. */
export function GlassTip({ active, payload, label, fmt, head }: TipProps) {
  if (!active || !payload?.length) return null;
  return (
    <div className="glass glass-hi px-3 py-2 text-xs" style={{ borderRadius: 14 }}>
      <p className="mb-1 text-mute">{head ? head(String(label)) : label}</p>
      {payload.map((p) => (
        <p key={String(p.dataKey)} className="flex items-center gap-2">
          <i className="inline-block h-2 w-2 rounded-full" style={{ background: p.color }} />
          {p.name}<b className="ml-auto pl-3">{fmt ? fmt(Number(p.value)) : p.value}</b>
        </p>
      ))}
    </div>
  );
}
