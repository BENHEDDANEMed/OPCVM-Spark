"use client";
import { useState } from "react";
import { Glass } from "./Glass";

/** Rapport publié (si l'administrateur Power BI autorise « Publier sur le web »). Vide = on affiche les captures. */
const REPORT_URL = process.env.NEXT_PUBLIC_POWERBI_URL;

/** Captures des pages du rapport, à déposer dans web/public/powerbi/ (voir POWERBI.md). */
const PAGES = [
  { title: "Vue d'ensemble", image: "/powerbi/vue-ensemble.png" },
  { title: "Prévisions et modèles", image: "/powerbi/previsions-modeles.png" },
];

function Screenshots() {
  const [current, setCurrent] = useState(0);
  const [missing, setMissing] = useState(false);
  const page = PAGES[current];
  return (
    <Glass className="space-y-3 !p-3 sm:!p-4">
      <div className="flex flex-wrap gap-2">
        {PAGES.map((p, i) => (
          <button key={p.title} onClick={() => { setCurrent(i); setMissing(false); }}
                  className={`lift rounded-full px-4 py-1.5 text-sm font-semibold ${i === current ? "bg-accent text-white" : "text-mute"}`}>
            {p.title}
          </button>
        ))}
      </div>
      {missing ? (
        <p className="p-6 text-sm text-mute">
          Capture introuvable : ajoutez <code>web/public{page.image}</code> (voir POWERBI.md).
        </p>
      ) : (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={page.image} alt={`Rapport Power BI, page « ${page.title} »`} onError={() => setMissing(true)}
             className="w-full rounded-xl border border-white/10" />
      )}
      <p className="px-1 text-xs text-mute">
        Rapport construit dans Power BI Desktop à partir des CSV exportés par le pipeline Spark (fichier .pbix fourni avec le projet).
      </p>
    </Glass>
  );
}

export function PowerBIPanel() {
  if (!REPORT_URL) return <Screenshots />;
  return (
    <Glass className="space-y-3 !p-3 sm:!p-4">
      <iframe src={REPORT_URL} title="Rapport Power BI : flux d'actifs des OPCVM" allowFullScreen
              className="aspect-[16/10] w-full rounded-xl border-0 bg-white/5" />
      <p className="flex flex-wrap justify-between gap-2 px-1 text-xs text-mute">
        <span>Rapport construit dans Power BI à partir des CSV exportés par le pipeline Spark.</span>
        <a href={REPORT_URL} target="_blank" rel="noreferrer" className="font-semibold text-accent">Ouvrir dans un nouvel onglet</a>
      </p>
    </Glass>
  );
}
