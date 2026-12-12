import { ForecastPanel } from "@/components/ForecastPanel";
import { Hero } from "@/components/Hero";
import { LivePanel } from "@/components/LivePanel";
import { ModelsPanel } from "@/components/ModelsPanel";
import { PowerBIPanel } from "@/components/PowerBIPanel";
import { RegimesPanel } from "@/components/RegimesPanel";
import { Section, Shell } from "@/components/Shell";
import { DataProvider } from "@/lib/data";

const SECTIONS: (Section & { hint: string; Panel: () => React.JSX.Element })[] = [
  { id: "temps-reel", title: "Flux en direct", icon: "pulse", hint: "Les fichiers hebdomadaires arrivent un par un, Spark les ingère par micro-batch.", Panel: LivePanel },
  { id: "previsions", title: "Prévisions", icon: "trend", hint: "Choisissez une catégorie pour comparer le réel et le prévu.", Panel: ForecastPanel },
  { id: "modeles", title: "Modèles", icon: "bars", hint: "Trois modèles Spark MLlib face à deux références simples.", Panel: ModelsPanel },
  { id: "regimes", title: "Régimes de marché", icon: "rings", hint: "Les semaines se regroupent selon la direction des flux.", Panel: RegimesPanel },
  { id: "reporting", title: "Reporting Power BI", icon: "table", hint: "Le même résultat Spark, exploré dans un rapport Power BI interactif.", Panel: PowerBIPanel },
];
const NAV: Section[] = [{ id: "vue", title: "Vue d'ensemble", icon: "grid" }, ...SECTIONS];

export default function Home() {
  return (
    <DataProvider>
      <Shell sections={NAV}>
        <div id="vue" className="scroll-mt-24"><Hero /></div>
        {SECTIONS.map(({ id, title, hint, Panel }) => (
          <section key={id} id={id} className="scroll-mt-24 space-y-5">
            <div>
              <h2 className="text-3xl font-semibold">{title}</h2>
              <p className="mt-1 text-mute">{hint}</p>
            </div>
            <Panel />
          </section>
        ))}
      </Shell>
    </DataProvider>
  );
}
