# Dictionnaire des mesures (socle commun aux 3 outils)

Les tables sont produites par `python socle/preparer.py` dans `data/`. Les définitions sont celles du projet 23 (`R/indicateurs.R`).

## Modèle de données

| Table | Grain | Clés | Remarque |
|---|---|---|---|
| `fait_passages_jour` | 1 jour × 1 département | `date`, `dep` | 5 départements, 2017-2023. `jour_pic` est déjà calculé (au-dessus du 99e centile du département) |
| `fait_passages_france_jour` | 1 jour | `date` | Série France (93 départements à série complète), avec sa population. **Jamais additionnée à la région** |
| `dim_departement` | département | `dep` | Code et libellé |
| `dim_population` | département × année | `dep`, `annee` | Population INSEE au 1er janvier |
| `fait_epidemies_semaine` | semaine × département × pathologie | `semaine`, `dep`, `pathologie` | Taux ODISSE. `semaine` = lundi, comme dans `fait_passages_jour` |
| `dim_etablissement_sae` | service d'urgence | `finess` | `part_80` et `taux_hospit` sont précalculés. `taux_hospit` est vide si le service ne déclare pas ses hospitalisations |
| `contours_departements` | point de polygone | `dep` | Pour Tableau (polygones). Looker Studio et Qlik cartographient par code de département |

Relations :
- `dep` relie les tables de faits à `dim_departement` ;
- (`dep`, `annee`) relie `fait_passages_jour` à `dim_population` ;
- (`dep`, `semaine`) relie `fait_passages_jour` à `fait_epidemies_semaine`.

## Mesures

| Code | Mesure | Définition | Piège |
|---|---|---|---|
| M1 | Passages | `SUM(nb_passages)` | Les valeurs DREES ont une décimale : ne pas arrondir avant de sommer |
| M2 | Évolution 2019 → 2023 | Passages 2023 / passages 2019 − 1 | Comparer des années **complètes** |
| M3 | Taux de recours | 10 000 × passages de l'année / population de la même année | La population ne s'additionne **pas** sur les jours. Agréger d'abord les passages à l'année, puis joindre la population |
| M4 | Indice jour de semaine | Moyenne des passages de ce jour de semaine / moyenne de tous les jours | Moyenne de lignes quotidiennes, pas une somme |
| M5 | Journées de pic | `COUNT` des lignes où `jour_pic` est vrai | Seuil propre à chaque département, déjà calculé dans le socle |
| M6 | Taux d'hospitalisation pondéré | Σ hospitalisés / Σ passages, **sur les services qui déclarent** | Faire la moyenne des ratios des services fausse le résultat (moyenne non pondérée) |

### Taux de recours (M3) dans chaque outil

- **Looker Studio** : créer dans BigQuery une vue `annuel_dep` qui joint les passages annuels à la population. Le champ calculé est `10000 * SUM(passages) / SUM(population)` : au grain année × département, la somme des populations est juste.
- **Tableau** : `10000 * SUM([Nb Passages]) / SUM({ FIXED [Dep], [Annee] : MIN([Population]) })`.
- **Qlik** : `10000 * Sum(nb_passages) / Sum(Aggr(Only(population), dep, annee))`.

## Chiffres de référence pour la recette (`data/reference.csv`)

| Code | Indicateur | Valeur attendue |
|---|---|---|
| R01 | Passages 2023, région | 1 989 704,5 |
| R02 | Évolution 2019 → 2023, région | −2,55 % |
| R03 | Taux de recours 2023, région | 3 320,49 pour 10 000 habitants |
| R04 / R05 | Taux 2023 le plus élevé | Aisne (02), 4 059,79 |
| R06 | Évolution 2019 → 2023, Pas-de-Calais | +8,08 % (le +8,1 % du projet 23) |
| R07 | Indice du lundi, région | 1,10 |
| R08 | Journées de pic 2017-2023 | 130 |
| R09 | Services d'urgence SAE 2023 | 64 |
| R10 | Taux d'hospitalisation pondéré | 20,74 % |

Chaque outil doit afficher ces 10 valeurs, arrondies de la même façon. Un écart indique une erreur de modèle, pas d'arrondi.
