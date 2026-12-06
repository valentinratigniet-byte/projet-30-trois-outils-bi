"""Recette hors outils : recalcule les 10 chiffres de référence depuis les tables de data/ et les compare à data/reference.csv.

Usage : python socle/verifier.py   (code de sortie 1 si un chiffre diffère)
"""
from pathlib import Path

import pandas as pd

D = Path(__file__).resolve().parent.parent / "data"
lire = lambda f: pd.read_csv(D / f, dtype={"dep": str, "finess": str})

p, pop, sae = lire("fait_passages_jour.csv"), lire("dim_population.csv"), lire("dim_etablissement_sae.csv")
an = p.groupby(["dep", "annee"], as_index=False)["nb_passages"].sum().merge(pop, on=["dep", "annee"])
reg = an.groupby("annee")[["nb_passages", "population"]].sum()
a23, a19 = an[an.annee == 2023].set_index("dep"), an[an.annee == 2019].set_index("dep")
taux23 = 1e4 * a23["nb_passages"] / a23["population"]
decl = sae[sae["dtMCO"].notna()]
calcul = {
    "R01": reg.loc[2023, "nb_passages"],
    "R02": 100 * (reg.loc[2023, "nb_passages"] / reg.loc[2019, "nb_passages"] - 1),
    "R03": 1e4 * reg.loc[2023, "nb_passages"] / reg.loc[2023, "population"],
    "R04": taux23.idxmax(),
    "R05": taux23.max(),
    "R06": 100 * (a23.loc["62", "nb_passages"] / a19.loc["62", "nb_passages"] - 1),
    "R07": p.groupby("jour_semaine")["nb_passages"].mean()["lundi"] / p["nb_passages"].mean(),
    "R08": int(p["jour_pic"].sum()),
    "R09": len(sae),
    "R10": 100 * (decl["taux_hospit"] * decl["PASSU"]).sum() / decl["PASSU"].sum(),
}
ref = pd.read_csv(D / "reference.csv", dtype={"valeur": str}).set_index("code")["valeur"]
ecarts = 0
for code, v in calcul.items():
    obtenu = f"{v:.2f}" if isinstance(v, float) else str(v)
    ok = obtenu == ref[code]
    ecarts += not ok
    print(f"{code}  attendu {ref[code]:>12}  obtenu {obtenu:>12}  {'OK' if ok else 'ÉCART'}")
print(f"{10 - ecarts}/10")
raise SystemExit(1 if ecarts else 0)
