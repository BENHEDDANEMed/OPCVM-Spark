# OPCVM Maroc — prévision des flux d'actifs avec Apache Spark

Mini-projet *Processus décisionnel Big Data* (5e année IA & Data).

**Problème** : où va l'argent des fonds de placement marocains ? On prévoit la variation hebdomadaire de l'actif net de chaque catégorie d'OPCVM (Actions, Monétaire, Obligations…) pour donner un signal d'alerte aux gestionnaires et au régulateur.

**Source** : statistiques hebdomadaires des OPCVM publiées par l'AMMC sur [data.gov.ma](https://data.gov.ma/data/fr/dataset/stat-hebdo-opcvm-2025) (une fiche par année, `stat-hebdo-opcvm-AAAA`, 2016 → 2026, licence ODbL). 562 semaines exploitables.

## Architecture

```
data.gov.ma (API CKAN) ── collect.py ──> data/raw        ≈ 950 fichiers .xls/.xlsx
        extract.py ──> data/staging                       1 CSV par semaine : actif net + indices + flux
        feeder.py  ──> data/stream_in                     dépôt progressif (flux simulé)
        streaming.py (Spark Structured Streaming) ──> bronze (Parquet)
        transform.py (Spark SQL)                  ──> silver ──> gold (features)
        train.py (Spark MLlib)                    ──> metrics.json, predictions, clusters, model
        api/main.py (FastAPI + Spark SQL)         ──> /api/*
        web/ (Next.js + Tailwind + Recharts)      ──> tableau de bord
```

| Exigence de l'énoncé | Où |
|---|---|
| Collecte depuis data.gov.ma | `src/collect.py` |
| Traitement temps réel | `src/streaming.py` (Structured Streaming, démo live dans l'interface) |
| Prétraitement Spark SQL | `src/transform.py` + requêtes du notebook |
| Machine learning MLlib | `src/train.py` (régression + KMeans) |
| Application à backend Spark | `api/main.py` (chaque réponse = requête Spark SQL) + `web/` |
| Notebook commenté | `notebooks/opcvm_pipeline.ipynb` |
| Bonus Databricks | notebook `notebooks/opcvm_databricks.py`, voir plus bas |

Aucun paramètre n'est écrit dans le code : chemins, années, retards, hyperparamètres, seuils sont dans **`config.yaml`**.

## Installation et lancement

Prérequis : Java 17+ (testé avec 21), Python 3.10+, Node 20+.

```powershell
pip install -r requirements.txt
cd web; npm install; cd ..
```

1. Pipeline complet (≈ 25 min la première fois, surtout le téléchargement ; ensuite `--skip-download`) :
   ```powershell
   bash run_pipeline.sh               # ou : bash run_pipeline.sh --skip-download
   ```
2. Application :
   ```powershell
   ./start.ps1                         # API http://127.0.0.1:8000/docs + interface http://localhost:3000
   ```
   Si vous relancez le pipeline à la main, redémarrez l'API ; les mises à jour automatiques, elles, rechargent l'API seules.
3. Tests : `python -m pytest tests`

Sous Windows, `HADOOP_HOME` doit pointer vers un dossier contenant `bin\winutils.exe` (déjà le cas ici : `C:\Hadoop`).

## Mise à jour automatique

L'API lance en tâche de fond `src/update.py` (réglages dans `config.yaml`, section `update` : première vérification après 60 s, puis toutes les 60 min). Le bouton « Vérifier maintenant » de l'interface la déclenche à la demande.

1. Les fiches des 2 dernières années sont revérifiées sur data.gov.ma et les nouveaux fichiers téléchargés.
2. Seules les semaines absentes de la table bronze sont extraites, ingérées (Structured Streaming, checkpoint) puis traitées : Spark SQL, entraînement MLlib.
3. L'API recharge ses vues Spark et l'interface se rafraîchit toute seule (le badge indique la date des données et l'heure de la dernière vérification).

Sans nouveauté, rien n'est recalculé (« Déjà à jour »). Vérifié sur une copie de travail : ajout d'une semaine → 1 semaine ingérée, 3 342 → 3 348 lignes gold, modèle réentraîné avec les mêmes résultats que le pipeline complet. En ligne de commande : `python src/update.py` (ou `--no-download`).

## Reporting Power BI

`src/export.py` écrit 5 CSV dans `data/results/powerbi/` (relancé à chaque mise à jour automatique). Un rapport Power BI les charge, et le site l'affiche dans la section « Reporting Power BI » : en iframe si le rapport est publié (`NEXT_PUBLIC_POWERBI_URL`), sinon sous forme de captures des deux pages (voir `POWERBI.md`). Le rapport publié ne se rafraîchit pas seul : il faut l'actualiser et le republier après de nouvelles semaines.

## Flux en direct (micro-batchs)

Le bouton « Lancer le flux » de l'interface rejoue les 12 dernières semaines (`streaming.demo_weeks`) : `feeder.py` dépose un fichier par seconde, Structured Streaming (`processingTime` = 1 s) les ingère un par un. **À chaque semaine reçue, Spark recalcule les variables (Spark SQL), applique le modèle MLlib sauvegardé et publie la prévision de la semaine suivante** ; une semaine plus tard, la prévision est comparée à la réalité (compteur « sens bien prévu »). Le flux est simulé et traité par micro-batchs, pas en temps réel strict ; l'historique d'avant la démo sert d'échauffement aux retards. Le rejeu est déterministe (mêmes fichiers, même modèle, graine fixe) : chaque lancement donne les mêmes chiffres. Sur 12 semaines (≈ 55 prévisions) l'échantillon est petit : le taux de réussite affiché n'est pas une mesure de performance fiable, celle-ci est dans le tableau des résultats (jeu de test, 555 observations).

## Méthode

- **Cible** : variation hebdomadaire (%) de l'actif net de la semaine suivante, par catégorie.
- **Variables** : retards (1 à 4) et moyennes glissantes (4 et 12 semaines) de la variation, du **flux net** (souscriptions − rachats, en % de l'actif) et du rendement de l'**indice de performance** de la catégorie ; taille, nombre de fonds, calendrier (mois, jours avant fin de mois), catégorie.
- **Validation** : découpage chronologique (80 % anciens / 20 % récents), graine fixe, aucune fuite du futur (les fenêtres Spark SQL n'utilisent que le passé).
- **Modèles** : régression linéaire, forêt aléatoire, GBT, comparés à 2 références (persistance, moyenne).
- **Exclusion** : la catégorie « Contractuel » (< 10 fonds, variations jusqu'à ±100 %) n'est pas modélisée ; elle reste visible dans les graphiques.
- **Clustering** : KMeans (k = 3) sur le profil hebdomadaire des catégories → régimes de marché.

## Résultats

Chiffres produits par `src/train.py` (fichier `data/results/metrics.json`), test = semaines après le 2024-08-23 (555 observations).

| Modèle | RMSE | MAE | R² | Sens (hausse/baisse) |
|---|---|---|---|---|
| Référence : persistance | 7,16 | 4,11 | -1,43 | 48 % |
| Référence : moyenne | 4,60 | 2,65 | -0,00 | 54 % |
| Régression linéaire | 4,11 | 2,53 | 0,20 | 59 % |
| **Forêt aléatoire** (principal) | 3,87 | 2,35 | 0,29 | 60 % |
| GBT | 4,38 | 2,56 | 0,09 | 58 % |
| Forêt aléatoire (sans flux ni indices) | 3,97 | 2,40 | 0,25 | 58 % |

**Lecture** : la forêt aléatoire réduit l'erreur de 16 % par rapport à la moyenne et devine le sens de la variation 60 % du temps. Les flux (souscriptions − rachats) et les indices de performance apportent un gain mesuré : R² 0,25 sans eux, 0,29 avec (ligne « sans flux ni indices »). Le signal reste faible : utile comme alerte, pas comme décision automatique ; la persistance est pire que la moyenne.

## Éthique et usage responsable

- Données publiques agrégées, aucune donnée personnelle.
- Le modèle ne doit pas servir à décider seul d'un placement : il est présenté avec ses métriques et son taux de réussite.
- Explicabilité : importance des variables affichée dans l'interface.

## Limites et pistes

- Données agrégées par catégorie (~3 300 lignes) : le volume « big data » vient du nombre de fichiers et du flux, pas des lignes.
- Quelques semaines manquantes selon les années ; 6 fichiers sans date dans leur nom sont ignorés.
- Le modèle principal est choisi après comparaison sur le jeu de test (léger optimisme possible) ; une validation glissante serait plus rigoureuse.
- Pistes : indices de marché externes (MASI, taux directeur) et répartition des porteurs de parts (personnes physiques / morales) présente dans les fichiers.

## Databricks (bonus)

Le même code (`src/`) tourne sur Databricks ; le notebook `notebooks/opcvm_databricks.py` (format source Databricks) enchaîne ingestion Structured Streaming, Spark SQL, MLlib, tables Delta et mini-flux avec prévision.

**Pas à pas (Free Edition, calcul serverless)**
1. Créer un compte sur databricks.com (Free Edition).
2. *Workspace → Create → Git folder* avec l'URL du dépôt (ou *Import* du dossier `opcvm-spark`). Ouvrir `notebooks/opcvm_databricks.py`.
3. *Catalog → workspace → default → Create → Volume*, nommé `opcvm`. Le chemin par défaut du notebook est `/Volumes/workspace/default/opcvm` (modifiable dans le widget `volume_path`).
4. Si le workspace n'a pas accès à data.gov.ma, téléverser `databricks/staging.zip` (562 semaines déjà extraites, 400 Ko) à la racine du Volume. Le notebook choisit seul : téléchargement si internet, sinon ce zip.
5. Calcul **Serverless**, puis *Run all* (quelques minutes). Les tableaux et graphiques s'affichent avec `display()` ; les résultats sont aussi publiés en tables Delta (`opcvm_gold`, `opcvm_predictions`, `opcvm_regimes`), utilisables dans un tableau de bord AI/BI.

**Adaptations faites pour Databricks** : chemins dans le Volume (variable `OPCVM_BASE`), session Spark fournie par la plateforme, trigger `availableNow` seul (le serverless n'accepte pas `processingTime`), noms des variables calculés sans métadonnées Spark (absentes avec Spark Connect).

**Vérifié** : le notebook a été exécuté de bout en bout sur Databricks Free Edition (calcul serverless, données dans un Volume) : ingestion Structured Streaming, Spark SQL, MLlib, rejeu avec prévision. En local, le même code donne : forêt aléatoire RMSE 3,868 ; rejeu 28/55.

**Difficultés rencontrées sur Databricks (serverless = Spark Connect)** : `foreachBatch` ne peut pas capturer la session Spark ni le modèle (ingestion réécrite en Parquet direct + rejeu Python) ; la requête de streaming pouvait ne pas se terminer sur un Volume (arrêt forcé après `ingest_timeout_seconds`) ; un checkpoint laissé par un essai raté faisait croire que tout était déjà ingéré (réinitialisé si la table bronze est vide).

## Outils d'IA utilisés

Claude (Anthropic) a aidé à écrire le code et ce README ; les résultats proviennent des scripts ci-dessus.

## Crédits

Projet d'équipe — dépôt : [BENHEDDANEMed/OPCVM-Spark](https://github.com/BENHEDDANEMed/OPCVM-Spark).
Contributeurs : BENHEDDANEMed ([@BENHEDDANEMed](https://github.com/BENHEDDANEMed)), Zineb BAQLOUL ([@BAQLOULZINEB](https://github.com/BAQLOULZINEB)).
