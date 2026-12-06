# Note de décision : quel outil pour le tableau de bord de l'observatoire des urgences ?

*Destinataires : direction de l'observatoire régional, référent ARS. Rédigée le 05/12/2026.*

## Recommandation

**Démarrer avec Data Studio (ex-Looker Studio) branché sur BigQuery**, tant que le tableau de bord ne diffuse que des **données ouvertes** (DREES, INSEE, SAE). C'est le seul des trois outils à 0 € qui permette un partage **privé** par lien.
**Passer à Qlik Cloud (ou à un outil sous licence équivalent) le jour où des données non publiques entrent dans le tableau de bord** (résumés de passage RPU, données par établissement non diffusées), parce qu'il faudra alors une sécurité par ligne et des mesures gouvernées.
**Tableau Public n'est pas une option pour l'observatoire** : tout ce qui y est publié est visible de tous, et l'offre privée est payante.

## Ce qui a été comparé

Le même tableau de bord (3 pages, 10 chiffres clés) a été construit dans les trois outils, sur le même socle de données ([`socle/`](socle/)). Chaque outil a été contrôlé contre les mêmes 10 valeurs de référence ([`recette.csv`](recette.csv)).

| Critère | Data Studio | Tableau Public | Qlik Cloud |
|---|---|---|---|
| **Coût** | 0 € (quota BigQuery gratuit, utilisé à moins de 1 %) | 0 €, mais **tout est public** | Essai de 30 jours, puis licence payante |
| **Accès** | Compte Google | Application PC + compte | **Adresse e-mail professionnelle obligatoire** |
| **Temps de construction** (mesuré, [`temps.csv`](temps.csv)) | ≈ 1 h | ≈ 5 h | ≈ 1 h, compte compris |
| **Recette vérifiée** | 6 / 10 | 5 / 10 relues à l'écran | **10 / 10** (calculées par l'API) |
| **Partage** | Lien privé ou public, gratuit | Public uniquement | Espaces partagés, sous licence |
| **Mesures gouvernées** | Champs calculés propres à chaque source | Champs calculés dans le classeur | Script de chargement + set analysis, réutilisables |
| **Modèle de données** | Une source par graphique (les fusions sont limitées) | Relations entre sources | Modèle associatif : toutes les tables sont filtrées ensemble |
| **Automatisation** | Faible (pas d'API de construction) | Fichier XML générable par script | **API complète** : app, script, feuilles, rechargement |

## Ce que la construction a appris (les pièges qui faussent un chiffre)

- **Data Studio** : un tableau groupé par nom d'établissement affichait **49 lignes au lieu de 64** et additionnait les taux des services homonymes. Il faut grouper par FINESS et par type de service.
- **Qlik** : un format pourcentage écrit avec un point alors que le séparateur décimal est la virgule **arrondit à l'entier sans aucun message** (−3 % au lieu de −2,55 %).
- **Tableau Public** : il refuse toute source qui n'est pas un extrait. La carte des départements restait vide tant qu'un champ de dimension était placé en info-bulle : il faut le mettre en détail. De même, une palette de couleurs par valeur est ignorée une fois publiée en ligne : il faut passer par une couleur numérique.
- **Tous les outils** : le taux de recours se calcule sur les passages **agrégés à l'année** avant d'y joindre la population. Une jointure naïve donne 9,1 au lieu de 3 320 pour 10 000 habitants.

## Limites de cette note

- Les durées ont été mesurées lors d'une construction **assistée par script**. Elles comparent les outils entre eux, pas le temps qu'y passerait un débutant.
- La sécurité par ligne (un établissement ne voit que ses services) **n'a pas été testée** dans les trois outils. C'est le prochain point à vérifier avant tout passage à des données non publiques.
- Les écarts de recette viennent surtout de la **profondeur de vérification** (Qlik interrogé par son API, les deux autres relus à l'écran), pas d'une erreur de calcul constatée.
