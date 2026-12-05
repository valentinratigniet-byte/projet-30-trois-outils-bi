# Projet 30 — Un tableau de bord, trois outils (Tableau, Looker Studio, Qlik Sense)

Cadrage du 05/12/2026. Feuille de route : `../ROADMAP_projets_28-36.md`, 1er projet dans l'ordre retenu.

## La question métier

**Un observatoire régional des urgences veut un tableau de bord pour l'ARS et les établissements. Quel outil choisir ?**
On construit le même tableau de bord dans trois outils, puis on rédige une note de décision.
C'est le livrable d'un business analyst ou d'un data analyst à qui on demande « lequel on prend ? ».

## Données : celles du projet 23, déjà propres et testées

| Fichier (`projet-23-urgences-hdf-r/data/`) | Lignes | Contenu |
|---|---|---|
| `passages_hdf.csv` | 15 336 | Passages aux urgences par jour et par département, 2017-2023 (DREES) |
| `population_hdf.csv` | 42 | Population par département et par année (INSEE), pour le taux de recours |
| `epidemies_hdf.csv` | 4 577 | Taux de passages hebdomadaires pour bronchiolite, gastro et grippe (ODISSE) |
| `sae_urgences_hdf_2023.csv` | 64 | Les 64 services d'urgence réels (SAE 2023) |
| `contours_hdf.csv` | 7 675 | Contours des 5 départements |

Les chiffres se recoupent avec le projet 23 : les résultats doivent être **identiques au passage près** dans les trois outils. C'est le contrôle de recette.

## Les 3 pages, identiques dans chaque outil

1. **Vue régionale** :
   - indicateurs clés (passages 2023, évolution depuis 2019, taux pour 10 000 habitants) ;
   - courbe mensuelle ;
   - filtre par département.
2. **Territoires** :
   - carte des taux de recours ;
   - saisonnalité (indice par jour de la semaine et par mois) ;
   - journées de pic.
3. **Épidémies et établissements** :
   - passages face aux taux d'épidémie par semaine ;
   - tableau des 64 services, filtrable, avec la part des patients de 80 ans et plus et le taux d'hospitalisation.

## Outils et conditions

| Outil | Accès | Source branchée | Limite à connaître |
|---|---|---|---|
| **Tableau Public** | Application gratuite pour PC | Fichiers CSV | Tout ce qui est publié est **public** : seules des données ouvertes, ce qui est le cas ici |
| **Looker Studio** | Gratuit, compte Google | **BigQuery** (dataset `urgences_hdf`, moins de 2 Mo) | Écrire « Looker Studio » sur le CV, jamais « Looker » seul |
| **Qlik Sense** (Qlik Cloud) | Essai gratuit, durée à vérifier le jour J (30 jours annoncés) | Fichiers CSV et script de chargement Qlik | Créer le compte **en dernier**, ne rien souscrire à la fin, exporter les captures et le `.qvf` avant l'expiration |

## Budget : règle de la moitié du gratuit

| Quota | Limite (X) | Plafond (0,5X) | Projet 30 | Comment c'est tenu |
|---|---|---|---|---|
| Requêtes BigQuery | 1 To par mois | 500 Go | Moins de 1 Go par mois (tables de 2 Mo, cache de Looker Studio) | Quota de 16 Go par jour déjà posé |
| Stockage BigQuery | 10 Go | 5 Go | 2 Mo | — |
| Essai Qlik | Durée de l'essai | Tout faire dans la **première moitié** (environ 15 jours) | 2 à 3 séances | Pages et mesures préparées à l'avance |
| Tableau Public | 10 Go de stockage par compte | 5 Go | Moins de 5 Mo | — |

Coût : **0 €**, sans carte bancaire.

## Étapes

1. **Socle commun** : un modèle de données unique (une table de faits par jour et par département, avec ses dimensions), un dictionnaire des mesures (définition de chaque calcul) et les chiffres de référence recalculés depuis le projet 23 pour la recette.
2. **Looker Studio** sur BigQuery : chargement par script, 3 pages, lien public.
3. **Tableau Public** : 3 pages en tableau de bord, publication.
4. **Qlik Sense** : script de chargement, modèle associatif, 3 feuilles, captures et export.
5. **Recette** : les mêmes 10 chiffres clés dans les 3 outils, avec un tableau de contrôle.
6. **Note de décision d'une page** : critères (coût, temps de construction, carte, partage, gouvernance, courbe d'apprentissage), notés sur la base du temps réellement passé, puis une recommandation pour l'observatoire.
7. **Vitrine** : README avec les 3 liens et des captures côte à côte, publication, puis passage du portfolio à 27 projets.

Durée prévue : 1 semaine.

## Mots-clés gagnés (`ats_check.py`, seulement une fois le projet publié)

Tableau, Looker Studio, Qlik Sense, dataviz, comparatif d'outils, recette.
