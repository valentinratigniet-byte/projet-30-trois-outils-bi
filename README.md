# Un tableau de bord, trois outils : Tableau, Data Studio, Qlik

**Question métier** : un observatoire régional des urgences doit choisir l'outil de son tableau de bord. Le même tableau de bord a été construit dans les trois outils, sur les mêmes données, contrôlé contre les mêmes 10 chiffres. La conclusion tient en une page : **[NOTE_DE_DECISION.md](NOTE_DE_DECISION.md)**.

Les données sont celles des urgences des Hauts-de-France, 2017-2023 : DREES (passages quotidiens), INSEE (population) et SAE 2023 (64 services d'urgence). Elles reprennent le socle du projet 23.

## Résultat

- Tableau Public : [classeur en ligne](https://public.tableau.com/app/profile/valentin.ratigniet/viz/urgences_hdf_17965499959570)
- Data Studio : [rapport en ligne](https://lookerstudio.google.com/reporting/8be34af7-5d95-49a8-9437-8e6257b49d63) (requêtes BigQuery plafonnées à environ 20 visites par jour ; au-delà, le rapport affiche une erreur jusqu'au lendemain)

| | Data Studio (ex-Looker Studio) | Tableau Public | Qlik Cloud |
|---|---|---|---|
| Source | BigQuery | Extraits Hyper | Fichiers CSV + script de chargement |
| Construction | Interface web | Classeur `.twb` **généré par script** | App **construite par l'API** (script, feuilles, rechargement) |
| Recette (10 chiffres) | 6 / 10 | 5 / 10 | **10 / 10** |
| Coût | 0 € | 0 €, mais tout est public | Essai de 30 jours |

<table>
<tr><td><b>Data Studio</b> (même charte, appliquée dans l'interface)<br><img src="captures/looker_page1.png" width="420"></td>
<td><b>Qlik Cloud</b><br><img src="captures/qlik_feuille1.png" width="420"></td></tr>
<tr><td><img src="captures/looker_page2.png" width="420"></td>
<td><img src="captures/qlik_feuille2.png" width="420"></td></tr>
<tr><td></td><td><img src="captures/qlik_feuille3.png" width="420"></td></tr>
<tr><td colspan="2"><b>Tableau Public</b> (charte Petrol &amp; Ambre des rapports Power BI du portfolio)<br><img src="captures/tableau_page1.png" width="850"></td></tr>
<tr><td><img src="captures/tableau_page2.png" width="420"></td>
<td><img src="captures/tableau_page3.png" width="420"></td></tr>
</table>

## Contenu du dépôt

| Dossier | Rôle |
|---|---|
| [`socle/`](socle/) | Préparation des données (`preparer.py`), recette hors outils rejouée par la CI (`verifier.py`), chargement BigQuery, **dictionnaire des mesures** avec leurs pièges |
| [`data/`](data/) | Tables prêtes à l'emploi + `reference.csv`, les 10 valeurs attendues |
| [`tableau/`](tableau/) | `generer_twb.py` écrit le classeur, `extraits.py` produit les extraits Hyper exigés par Tableau Public |
| [`qlik/`](qlik/) | `construire.py` crée l'app, envoie les données, écrit le script, crée les 3 feuilles et vérifie la recette ; `captures.py` exporte les feuilles en PNG |
| [`guides/`](guides/) | Pas-à-pas Data Studio et pièges rencontrés |
| [`recette.csv`](recette.csv), [`temps.csv`](temps.csv) | Contrôle des 10 chiffres dans chaque outil, temps passé par outil |

## Refaire le projet

```bash
python socle/preparer.py                 # data/*.csv + contrôle des valeurs de référence
bash socle/charger_bigquery.sh           # BigQuery (projet GCP à adapter)
python tableau/extraits.py && python tableau/generer_twb.py   # puis ouvrir tableau/urgences_hdf.twb
python qlik/construire.py                # ~/.qlik/cle.txt : URL de l'espace Qlik + clé API
```

La clé Qlik est lue hors du dépôt et n'y est jamais écrite.

## Ce que le projet montre

- **Recette** : définir 10 chiffres de référence avant de construire, puis les vérifier outil par outil.
- **Pièges de mesure** : taux de recours (population à ne pas additionner), moyenne pondérée contre moyenne simple, regroupement qui fusionne des services homonymes.
- **Automatisation** : un classeur Tableau écrit en XML et une app Qlik construite par l'API, donc reproductibles.
- **Décision** : une note d'une page, avec ses critères, sa recommandation et ses limites.
