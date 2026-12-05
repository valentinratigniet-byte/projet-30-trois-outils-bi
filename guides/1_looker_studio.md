# Étape 2 : Looker Studio sur BigQuery

Les données sont déjà dans BigQuery : projet `portfolio-data-vr`, dataset `urgences_hdf` (chargé par `socle/charger_bigquery.sh`).
**Note l'heure de début et de fin de chaque séance** dans `temps.csv` : la note de décision repose sur ces mesures.

## 0. Sources (5 min)
lookerstudio.google.com → Créer → Source de données → **BigQuery** → `portfolio-data-vr` → `urgences_hdf`. Ajouter :
- `annuel_dep` : les indicateurs annuels et le taux de recours ;
- `fait_passages_jour` : courbes, saisonnalité et pics ;
- `fait_epidemies_semaine`, `dim_etablissement_sae`.

Dans chaque source, passe `dep` en type **Géo → Département** (sinon la carte ne s'affiche pas). Laisse l'actualisation des données à 12 h : elle limite les requêtes, et les données ne bougent pas.

## Page 1 : Vue régionale
- **Fiches de données** (source `annuel_dep`, filtre `annee = 2023`) :
  - Passages = `SUM(passages)`, à comparer à R01 ;
  - Taux de recours = champ calculé `10000 * SUM(passages) / SUM(population)`, à comparer à R03.
- **Évolution 2019 → 2023** (R02) : champ calculé
  `SUM(CASE WHEN annee = 2023 THEN passages END) / SUM(CASE WHEN annee = 2019 THEN passages END) - 1`,
  au format pourcentage, **sans** filtre d'année.
- **Courbe mensuelle** (source `fait_passages_jour`) : dimension `date` au grain Année et mois, mesure `SUM(nb_passages)`.
- **Commande de filtre** sur `libelle_dep`.

## Page 2 : Territoires
- **Carte remplie** (source `annuel_dep`, filtre 2023) : lieu `dep`, couleur = taux de recours. L'Aisne doit être la plus foncée, à 4 059,79 (R05).
- **Indice par jour de la semaine** (source `fait_passages_jour`) : dimension `jour_semaine`, triée par `num_jour_semaine`. Mesure = champ calculé `AVG(nb_passages)`. Pour obtenir l'indice, divise par la moyenne globale dans un second champ : `AVG(nb_passages) / 1053.4`, 1 053,4 étant la moyenne de toutes les journées. Le lundi doit valoir 1,10 (R07).
- **Journées de pic** : fiche `COUNT` avec un filtre `jour_pic = true`, valeur attendue 130 (R08), puis un tableau des dates.

## Page 3 : Épidémies et établissements
- **Graphique combiné** : passages par semaine (source `fait_passages_jour`, dimension `semaine`) et taux d'épidémie (source `fait_epidemies_semaine`), reliés par une **fusion de données** sur `semaine` et `dep`.
- **Tableau des 64 services** (source `dim_etablissement_sae`) : établissement, département, `PASSU`, `part_80` et `taux_hospit` au format pourcentage, avec une mise en forme conditionnelle.
- **Taux d'hospitalisation pondéré** (R10, 20,74 %) : champ calculé
  `SUM(CASE WHEN dtMCO IS NOT NULL THEN IFNULL(dtMCO,0)+IFNULL(dtLS,0)+IFNULL(dtHAD,0)+IFNULL(dtEXT,0) END) / SUM(CASE WHEN dtMCO IS NOT NULL THEN PASSU END)`.
  Le piège : `AVG(taux_hospit)` donne une autre valeur, car c'est une moyenne non pondérée.

## Recette et publication
1. Reporte les 10 valeurs affichées dans `recette.csv` (colonne `looker_studio`).
2. Partager → **Toute personne disposant du lien peut consulter**.
3. Fais 3 captures en 1600 × 900 dans `captures/looker_*.png`.

## Réalisé le 05/12/2026 (Data Studio, ex-Looker Studio)
Rapport : https://datastudio.google.com/reporting/8be34af7-5d95-49a8-9437-8e6257b49d63 (privé pour l'instant, partage par lien à activer à la publication).
- Page 1 : 3 fiches (R03, R01, R02) + taux 2023 par département + passages par année.
- Page 2 : 64 services (R09), taux pondéré (R10), tableau SAE.
- Piège rencontré : le tableau groupé par nom d'établissement donne 49 lignes et additionne les taux ; il faut `finess` + `type` comme dimensions pour retrouver 64 lignes.
- Piège : une apostrophe dans un nom de champ calculé s'affiche `&apos;` dans le panneau.
- Non fait : page « jours et pics » (R07, R08) et R06, faute de la source `fait_passages_jour`.
- 1er accès à « Ajouter des données » : Data Studio exige d'accepter ses conditions d'utilisation (à faire soi-même).
