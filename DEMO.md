# Plan de soutenance — OPCVM Maroc (10 à 12 min + questions)

## Avant de passer (à faire 15 min avant)

```powershell
cd opcvm-spark
.\start.ps1          # API sur :8000, site sur :3000
```

- Ouvrir http://localhost:3000 et vérifier le badge « Données à jour au 27 nov. 2026 ».
- Ouvrir dans d'autres onglets : la fiche data.gov.ma, `notebooks/opcvm_pipeline.ipynb`, le notebook Databricks (ou des captures).
- Fermer les autres programmes (Spark consomme de la mémoire) ; brancher le secteur.
- Plan B si l'API ne démarre pas : captures d'écran des 5 sections + `data/results/metrics.json`.

## Déroulé

| Min | Ce qu'on montre | Ce qu'on dit |
|---|---|---|
| 0:00–1:00 | Titre du site | Question posée : « où va l'argent des fonds marocains ? » Les OPCVM gèrent ~815 Mds DH ; l'AMMC publie un fichier Excel par semaine. Objectif : prévoir la variation de l'actif net de la semaine suivante, par catégorie. |
| 1:00–2:00 | Fiche data.gov.ma (`stat-hebdo-opcvm-2025`) | Source officielle, licence ODbL, 562 semaines (2016 → 2026), 952 fichiers Excel aux formats qui changent d'une année à l'autre. |
| 2:00–3:30 | Schéma d'architecture (README) | Fichiers → **Structured Streaming** (bronze) → **Spark SQL** (silver/gold) → **MLlib** (modèles) → API FastAPI → Next.js. Tout est piloté par `config.yaml`. |
| 3:30–5:00 | Section « Vue d'ensemble » | Graphique en rivière : survoler une date. Le fond du site est lui-même piloté par les données (taille des taches = poids des catégories). |
| 5:00–7:00 | Section « Flux en direct » → bouton de démarrage | Rejeu des 12 dernières semaines, une par seconde. À chaque semaine reçue, Spark recalcule les variables et refait la prévision ; la semaine d'après, elle est comparée à la réalité. Les tuiles changent en direct. |
| 7:00–8:00 | Badge de mise à jour | Le pipeline se relance seul quand l'AMMC publie une nouvelle semaine (vérification toutes les 60 min, ou « Vérifier maintenant »). Rien n'est recalculé s'il n'y a rien de nouveau. |
| 8:00–10:00 | « Modèles » | Tableau comparatif (voir chiffres ci-dessous), importance des variables, ablation. Dire les limites avant qu'on nous les pose. |
| 10:00–11:00 | « Régimes de marché » | KMeans (MLlib) sur le profil hebdomadaire des catégories : phases de marché. |
| 11:00–12:00 | Databricks | Même code exécuté sur Databricks (bonus) : notebook, Volume, tables Delta. |

## Chiffres à connaître (test chronologique, 555 observations, coupure 2024-08-23)

| Modèle | RMSE | R² | Sens bien prévu |
|---|---|---|---|
| Référence : persistance | 7,16 | −1,43 | 48 % |
| Référence : moyenne | 4,60 | 0,00 | 54 % |
| Régression linéaire | 4,11 | 0,20 | 59 % |
| **Forêt aléatoire (retenue)** | **3,87** | **0,29** | **60 %** |
| GBT | 4,38 | 0,09 | 58 % |
| Forêt sans flux ni indices | 3,97 | 0,25 | 58 % |

- Variables les plus utiles : jours avant fin de mois, variation de la semaine, flux net (souscriptions − rachats).
- Flux et indices apportent +0,04 de R² (ablation).
- Rejeu live : 28 semaines-catégories sur 55 avec le bon sens (51 %). Échantillon trop petit pour conclure.

## Questions probables et réponses honnêtes

- **« C'est vraiment du temps réel ? »** Non : micro-batchs Spark sur des fichiers déposés (flux simulé, accepté par l'énoncé). Les données source sont hebdomadaires, donc il n'y a pas de temps réel à gagner.
- **« Pourquoi seulement 60 % de bon sens ? »** Les marchés sont difficiles à prévoir : on bat les références (persistance, moyenne) de façon nette sur le RMSE, mais le R² reste modeste (0,29). On le dit tel quel.
- **« Pourquoi la forêt aléatoire ? »** Meilleur score sur le test, mais choisie après avoir vu les résultats : c'est une limite, indiquée dans le README. Le test n'a pas servi à régler les hyperparamètres (fixés dans `config.yaml`).
- **« Pas de fuite de données ? »** Découpage chronologique 80/20, variables construites uniquement à partir du passé (LAG, moyennes glissantes), graine fixe 42.
- **« Pourquoi exclure la catégorie Contractuel ? »** Moins de 10 fonds, variations de ±100 % : du bruit. Décision dans `config.yaml`.
- **« Et Databricks ? »** Le chemin Databricks a été exécuté en local (mêmes résultats) ; si le workspace est disponible, montrer l'exécution réelle, sinon dire clairement ce qui a été testé.
- **« Éthique ? »** Données agrégées publiques, aucune donnée personnelle ; la prévision n'est pas un conseil en investissement (section du README).

## À répartir si vous êtes plusieurs

Une personne parle et pilote le site ; l'autre répond sur le code (Spark SQL, MLlib) et sur Databricks.

## Avant le dépôt

- [ ] Sujet, jeu de données et lien de la fiche validés par les enseignants (pas encore fait).
- [ ] Rapport rédigé (voir le README comme base).
- [ ] Dossier déposé avant la session de votre groupe (soutenances du 14 au 18 décembre).
- [ ] Notebook Databricks essayé une fois sur votre workspace.
