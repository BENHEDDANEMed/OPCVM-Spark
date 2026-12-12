/** Noms lisibles des variables du modèle (présentation uniquement). */
const BASE: Record<string, string> = {
  var_week: "Variation de la semaine", var_month: "Variation du mois", var_year: "Variation de l'année",
  net_flow_pct: "Flux net", index_var_week: "Rendement de l'indice", index_level: "Niveau de l'indice",
  subscriptions_pct: "Souscriptions", n_funds: "Nombre de fonds", net_assets: "Actif net",
  log_net_assets: "Taille de la catégorie", share_pct: "Poids dans le marché",
  gap_days: "Jours depuis la dernière donnée", month: "Mois", days_to_month_end: "Jours avant fin de mois",
};

export function humanize(name: string): string {
  if (name.startsWith("cat_vec_")) return `Catégorie ${name.slice(8)}`;
  const m = name.match(/^(.*)_(lag|avg)(\d+)$/);
  if (m) return `${BASE[m[1]] ?? m[1]} ${m[2] === "lag" ? `(semaine −${m[3]})` : `(moyenne ${m[3]} sem.)`}`;
  return BASE[name] ?? name;
}
