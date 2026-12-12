# Rapport Power BI — guide (30 à 45 min)

Le pipeline Spark écrit 5 CSV dans `data/results/powerbi/` (`python src/export.py`, appelé aussi par la mise à jour automatique) :

| Fichier | Contenu | Lignes |
|---|---|---|
| `historique.csv` | actif net, nombre de fonds, variations, indice, flux net, par semaine et catégorie | 3 348 |
| `predictions.csv` | réel, prévu, erreur, `split` (train / test), par semaine et catégorie | 2 765 |
| `regimes.csv` | régime de marché (KMeans) de chaque semaine | 553 |
| `modeles.csv` | RMSE, MAE, R², sens bien prévu, par modèle | 6 |
| `importances.csv` | importance des variables du modèle retenu | 10 |

## 1. Charger les données
1. Power BI Desktop → **Obtenir les données → Texte/CSV**, choisir les 5 fichiers, **Charger**.
2. Vérifier les types : `week` en **Date**, `net_assets` en **Nombre décimal**.
3. **Modèle** : relier `historique[week]` → `predictions[week]` et `regimes[week]` (plusieurs-à-plusieurs, filtre dans les deux sens), et `historique[category]` → `predictions[category]`.

## 2. Mesures (Accueil → Nouvelle mesure)
```DAX
Actif net (Mds DH) = SUM(historique[net_assets]) / 1e9
Variation hebdo moyenne (%) = AVERAGE(historique[var_week])
Flux net moyen (%) = AVERAGE(historique[net_flow_pct])
Erreur absolue moyenne = AVERAGE(ABS(predictions[error]))
Sens bien prévu (%) =
    DIVIDE(
        COUNTROWS(FILTER(predictions, SIGN(predictions[actual]) = SIGN(predictions[predicted]))),
        COUNTROWS(predictions))
```
La dernière mesure doit se filtrer sur `split = "test"` (segment) : c'est la valeur de 60 % du README.

## 3. Page 1 « Vue d'ensemble »
- 3 cartes : **Actif net (Mds DH)** (dernière semaine), **Variation hebdo moyenne**, **Flux net moyen**.
- Graphique en aires empilées : axe `week`, légende `category`, valeur *Actif net (Mds DH)*.
- Segments : **category** et une plage de **week**.
- Graphique en barres : *Flux net moyen* par `category`.

## 4. Page 2 « Prévisions et modèles »
- Courbes : `week` en axe, `actual` et `predicted` en valeurs ; segment `category` et segment `split` (choisir « test »).
- Tableau `modeles` : trier par RMSE croissant, mise en forme conditionnelle sur la colonne RMSE.
- Barres horizontales : `importances` (variable, importance).
- Nuage ou bandes `regimes[regime]` selon `week` pour montrer les phases de marché.

## 5. Afficher le rapport dans le site

**Cas A : « Publier sur le web » est autorisé** (compte personnel ou administrateur d'accord) : Power BI (service) → Fichier → Incorporer → Publier sur le web (public) → copier le lien dans `web/.env.local` : `NEXT_PUBLIC_POWERBI_URL=https://app.powerbi.com/view?r=...`, puis relancer le site. Le rapport devient visible par toute personne ayant le lien ; les données sont publiques (AMMC, licence ODbL), mais ne le faites jamais avec des données privées.

**Cas B : l'option est bloquée** (message « Contactez votre administrateur », cas de l'école) : le site affiche des captures des deux pages.
1. Dans Power BI Desktop, mettez la page en plein écran (Affichage → Ajuster à la page), puis faites une capture avec Windows + Maj + S (touche Windows, flèche Maj, et S).
2. Enregistrez-les en PNG, sous ces noms exacts :
   - `web/public/powerbi/vue-ensemble.png`
   - `web/public/powerbi/previsions-modeles.png`
3. Relancez le site (`start.ps1`) : la section « Reporting Power BI » montre les deux pages sous forme d'onglets.
4. Le fichier `powerbi/opcvm.pbix` reste le rapport interactif, à ouvrir pendant la soutenance.

## Mise à jour
Le rapport publié ne se rafraîchit pas tout seul : après de nouvelles semaines, rouvrez le `.pbix`, cliquez sur **Actualiser** (les CSV sont à jour), puis republiez. Le lien reste le même si vous remplacez le rapport existant.

## Pour la soutenance
Gardez le fichier `.pbix` et 2 captures d'écran en secours : l'intégration demande internet.
