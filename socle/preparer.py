"""Socle commun aux 3 outils : tables prêtes à charger + chiffres de référence pour la recette.

Source : les CSV du projet 23 (déjà contrôlés). Mêmes définitions que projet-23/R/indicateurs.R.
Usage : python socle/preparer.py   (écrit data/*.csv et data/reference.csv)
"""
from pathlib import Path

import pandas as pd

ICI = Path(__file__).resolve().parent.parent
SRC = ICI.parent / "projet-23-urgences-hdf-r" / "data"
OUT = ICI / "data"
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
OUT.mkdir(exist_ok=True)
lire = lambda f: pd.read_csv(SRC / f, dtype={"dep": str, "finess": str})

# Table de faits quotidienne, avec les colonnes calendrier (évite les calculs de dates dans chaque outil)
p = lire("passages_hdf.csv")
france = p[p["dep"] == "FR"]  # série nationale de comparaison : table à part, pour qu'aucun outil ne l'additionne à la région
p = p[p["dep"] != "FR"].copy()
p["date"] = pd.to_datetime(p["date"])
p["annee"], p["mois"] = p["date"].dt.year, p["date"].dt.month
p["jour_semaine"] = p["date"].dt.dayofweek.map(dict(enumerate(JOURS)))
p["num_jour_semaine"] = p["date"].dt.dayofweek + 1
p["semaine"] = (p["date"] - pd.to_timedelta(p["date"].dt.dayofweek, unit="D")).dt.date
seuil = p.groupby("dep")["nb_passages"].transform(lambda s: s.quantile(0.99))  # quantile type 7 = R par défaut
p["jour_pic"] = p["nb_passages"] > seuil

dep = p[["dep", "libelle_dep"]].drop_duplicates().sort_values("dep")
pop_toutes = lire("population_hdf.csv")
pop = pop_toutes[pop_toutes["dep"] != "FR"]
epi = lire("epidemies_hdf.csv")
sae = lire("sae_urgences_hdf_2023.csv")
hospit = sae[["dtMCO", "dtLS", "dtHAD", "dtEXT"]].sum(axis=1, min_count=1)
sae["part_80"] = sae["dt80"] / sae["PASSU"]
sae["taux_hospit"] = hospit.where(sae["dtMCO"].notna()) / sae["PASSU"]

p.drop(columns="libelle_dep").to_csv(OUT / "fait_passages_jour.csv", index=False, date_format="%Y-%m-%d")
dep.to_csv(OUT / "dim_departement.csv", index=False)
france.drop(columns="libelle_dep").merge(pop_toutes[pop_toutes["dep"] == "FR"].drop(columns="dep"), left_on=pd.to_datetime(france["date"]).dt.year, right_on="annee").drop(columns=["dep"]).to_csv(OUT / "fait_passages_france_jour.csv", index=False)
pop.to_csv(OUT / "dim_population.csv", index=False)
epi.to_csv(OUT / "fait_epidemies_semaine.csv", index=False)
sae.to_csv(OUT / "dim_etablissement_sae.csv", index=False)
lire("contours_hdf.csv").to_csv(OUT / "contours_departements.csv", index=False)

# --- Chiffres de référence : chaque outil doit retrouver exactement ces valeurs ---
an = p.groupby(["dep", "annee"], as_index=False)["nb_passages"].sum().merge(pop, on=["dep", "annee"])
reg = an.groupby("annee")[["nb_passages", "population"]].sum()
a23 = an[an.annee == 2023].set_index("dep")
a19 = an[an.annee == 2019].set_index("dep")
taux23 = 1e4 * a23["nb_passages"] / a23["population"]
idx_jour = p.groupby("jour_semaine")["nb_passages"].mean() / p["nb_passages"].mean()
sae_calc = sae[sae["taux_hospit"].notna()]
ref = [
    ("R01", "Passages 2023, région", reg.loc[2023, "nb_passages"]),
    ("R02", "Évolution des passages 2019 → 2023, région (%)", 100 * (reg.loc[2023, "nb_passages"] / reg.loc[2019, "nb_passages"] - 1)),
    ("R03", "Taux de recours 2023, région (pour 10 000 hab.)", 1e4 * reg.loc[2023, "nb_passages"] / reg.loc[2023, "population"]),
    ("R04", "Taux de recours 2023 le plus élevé : département", taux23.idxmax()),
    ("R05", "Taux de recours 2023 le plus élevé : valeur", taux23.max()),
    ("R06", "Évolution 2019 → 2023, Pas-de-Calais (%)", 100 * (a23.loc["62", "nb_passages"] / a19.loc["62", "nb_passages"] - 1)),
    ("R07", "Indice du lundi, région (1 = journée moyenne)", idx_jour["lundi"]),
    ("R08", "Nombre de journées de pic (> 99e centile du département), 2017-2023", int(p["jour_pic"].sum())),
    ("R09", "Nombre de services d'urgence (SAE 2023)", len(sae)),
    ("R10", "Taux d'hospitalisation moyen pondéré, services qui le déclarent (%)",
     100 * hospit[sae["dtMCO"].notna()].sum() / sae_calc["PASSU"].sum()),
]
r = pd.DataFrame(ref, columns=["code", "indicateur", "valeur"])
r["valeur"] = r["valeur"].map(lambda v: f"{v:.2f}" if isinstance(v, float) else str(v))
r.to_csv(OUT / "reference.csv", index=False)
print(r.to_string(index=False))

# Auto-contrôles : le socle doit coller au projet 23 publié
assert len(dep) == 5 and len(sae) == 64
assert abs(float(r.loc[5, "valeur"]) - 8.1) < 0.05, "le +8,1 % du Pas-de-Calais (README projet 23) n'est pas retrouvé"

# Tables d'agrégats pour les outils sans moteur de jointure simple (Tableau Public, fichiers plats)
an.merge(dep, on="dep").rename(columns={"nb_passages": "passages"}).to_csv(OUT / "annuel_dep.csv", index=False)
heb = p.groupby(["dep", "semaine"], as_index=False).agg(passages=("nb_passages", "sum"), jours=("nb_passages", "size"))
heb = heb[heb["jours"] == 7].drop(columns="jours")  # semaines complètes, comme projet-23 rapprocher_epidemies()
heb["semaine"] = heb["semaine"].astype(str)
heb.merge(epi, on=["dep", "semaine"]).merge(dep, on="dep").to_csv(OUT / "hebdo_epidemies.csv", index=False)
# Contours + taux 2023 : carte en polygones (Tableau), ordre des points explicite
ct = lire("contours_hdf.csv")
ct["ordre"] = ct.groupby(["dep", "morceau", "anneau"]).cumcount()
ct["forme"] = ct["dep"] + "-" + ct["morceau"].astype(str) + "-" + ct["anneau"].astype(str)
ct.merge(taux23.rename("taux_recours_2023").reset_index(), on="dep").merge(dep, on="dep").to_csv(OUT / "carte_taux_2023.csv", index=False)
