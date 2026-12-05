"""Construit l'application Qlik Cloud du projet 30 par l'API, puis vérifie la recette.

Identifiants lus dans ~/.qlik/cle.txt (ligne 1 : https://<espace>.qlikcloud.com, ligne 2 : clé API),
jamais dans le dépôt.
Usage : python qlik/construire.py            (données + script + rechargement + recette + feuilles)
"""
import csv
import json
import pathlib
import ssl
import sys

import requests
import websocket

sys.stdout.reconfigure(encoding="utf-8")
RACINE = pathlib.Path(__file__).resolve().parents[1]
HOTE, CLE = [l.strip() for l in (pathlib.Path.home() / ".qlik" / "cle.txt").read_text(encoding="utf-8").splitlines()[:2]]
HOTE = HOTE.rstrip("/")
ENTETE = {"Authorization": f"Bearer {CLE}"}
NOM_APP = "Urgences Hauts-de-France (projet 30)"
FICHIERS = ["annuel_dep.csv", "fait_passages_jour.csv", "dim_etablissement_sae.csv"]

SCRIPT = r"""
SET ThousandSep=' ';
SET DecimalSep='.';
SET DateFormat='YYYY-MM-DD';

Annuel:
LOAD Text(dep) AS dep, annee, passages, population, libelle_dep
FROM [lib://DataFiles/annuel_dep.csv] (txt, utf8, embedded labels, delimiter is ',', msq);

// Préfixe j_ : le jour ne partage que dep avec Annuel (pas de clé synthétique dep+annee)
Jour:
LOAD Date#(date, 'YYYY-MM-DD') AS j_date, Text(dep) AS dep, nb_passages AS j_nb_passages,
     annee AS j_annee, mois AS j_mois, jour_semaine AS j_jour_semaine,
     num_jour_semaine AS j_num_jour_semaine, Date#(semaine, 'YYYY-MM-DD') AS j_semaine,
     If(jour_pic = 'True', 1, 0) AS j_pic
FROM [lib://DataFiles/fait_passages_jour.csv] (txt, utf8, embedded labels, delimiter is ',', msq);

// Champs vides du CSV = chaînes vides : drapeau explicite pour les services qui déclarent leurs hospitalisations
SAE:
LOAD Text(finess) AS finess, etablissement, Text(dep) AS dep, type, PASSU, part_80, taux_hospit,
     If(Len(Trim(dtMCO)) > 0, 1, 0) AS declare_hospit,
     RangeSum(dtMCO, dtLS, dtHAD, dtEXT) AS hospitalisations
FROM [lib://DataFiles/dim_etablissement_sae.csv] (txt, utf8, embedded labels, delimiter is ',', msq);
"""

TAUX = "10000 * Sum({<annee={2023}>} passages) / Sum({<annee={2023}>} population)"
MESURES = {  # code recette -> (libellé, expression)
    "R01": ("Passages 2023", "Sum({<annee={2023}>} passages)"),
    "R02": ("Évolution 2019-2023", "Sum({<annee={2023}>} passages) / Sum({<annee={2019}>} passages) - 1"),
    "R03": ("Taux de recours 2023", TAUX),
    "R04": ("Département au taux le plus élevé", f"FirstSortedValue(dep, -Aggr({TAUX}, dep))"),
    "R05": ("Taux le plus élevé", f"Max(Aggr({TAUX}, dep))"),
    "R06": ("Évolution Pas-de-Calais", "Sum({<annee={2023}, dep={'62'}>} passages) / Sum({<annee={2019}, dep={'62'}>} passages) - 1"),
    "R07": ("Indice du lundi", "Avg({<j_jour_semaine={'lundi'}>} j_nb_passages) / Avg(TOTAL j_nb_passages)"),
    "R08": ("Journées de pic", "Sum(j_pic)"),
    "R09": ("Services d'urgence", "Count(finess)"),
    "R10": ("Taux d'hospitalisation pondéré", "Sum({<declare_hospit={1}>} hospitalisations) / Sum({<declare_hospit={1}>} PASSU)"),
}


def api(methode, chemin, **kw):
    r = requests.request(methode, f"{HOTE}/api/v1/{chemin}", headers=ENTETE, timeout=60, **kw)
    if r.status_code >= 400:
        raise SystemExit(f"{methode} {chemin} -> {r.status_code} {r.text[:300]}")
    return r.json() if r.text else {}


def envoyer_fichiers():
    existants = {f["name"]: f["id"] for f in api("GET", "data-files?limit=100").get("data", [])}
    for nom in FICHIERS:
        corps = {"File": (nom, (RACINE / "data" / nom).read_bytes(), "text/csv")}
        if nom in existants:
            api("PUT", f"data-files/{existants[nom]}", files=corps, data={"Json": json.dumps({"name": nom})})
        else:
            api("POST", "data-files", files=corps, data={"Json": json.dumps({"name": nom})})
        print("fichier", nom)


def app_id():
    for a in api("GET", "items?resourceType=app&limit=100").get("data", []):
        if a["name"] == NOM_APP:
            return a["resourceId"]
    return api("POST", "apps", json={"attributes": {"name": NOM_APP}})["attributes"]["id"]


class Moteur:
    def __init__(self, app):
        self.ws = websocket.create_connection(f"{HOTE.replace('https', 'wss')}/app/{app}", header=[f"Authorization: Bearer {CLE}"],
                                              sslopt={"context": ssl.create_default_context()}, timeout=300)
        self.n = 0

    def appel(self, handle, methode, *params):
        self.n += 1
        self.ws.send(json.dumps({"jsonrpc": "2.0", "id": self.n, "handle": handle, "method": methode, "params": list(params)}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == self.n:
                if "error" in m:
                    raise SystemExit(f"{methode} : {m['error']}")
                return m["result"]


def recette(m, doc):
    attendu = {r["code"]: r["valeur"] for r in csv.DictReader(open(RACINE / "data" / "reference.csv", encoding="utf-8"))}
    lignes = []
    for code, (libelle, expr) in MESURES.items():
        v = m.appel(doc, "Evaluate", expr)["qReturn"]
        lignes.append((code, libelle, attendu.get(code), v))
        print(f"{code} {libelle:35} attendu {attendu.get(code):>12}  Qlik {v}")
    return lignes


PCT = {"qType": "F", "qnDec": 2, "qUseThou": 0, "qFmt": "0,00%", "qDec": ",", "qThou": " "}
NB = {"qType": "F", "qnDec": 0, "qUseThou": 1, "qFmt": "# ##0", "qDec": ",", "qThou": " "}
NB2 = {"qType": "F", "qnDec": 2, "qUseThou": 1, "qFmt": "# ##0,00", "qDec": ",", "qThou": " "}


_ids = iter(range(1, 1000))


def cid():  # identifiant de colonne attendu par le client Qlik (rendu des graphiques et tableaux)
    return f"p30c{next(_ids):03d}"


def mesure(libelle, expr, fmt=NB2):
    return {"qDef": {"qDef": expr, "qLabel": libelle, "qNumFormat": fmt, "cId": cid(), "autoSort": True},
            "qSortBy": {"qSortByNumeric": -1}, "numFormatFromTemplate": False}


def dim(champ, libelle, tri=None):
    return {"qDef": {"qFieldDefs": [champ], "qFieldLabels": [libelle], "cId": cid(), "autoSort": tri is None,
                     "qSortCriterias": [tri or {"qSortByNumeric": 1, "qSortByAscii": 1}]},
            "qNullSuppression": True, "qOtherTotalSpec": {}}


def cube(dims, mesures, largeur, **kw):
    n = len(dims) + len(mesures)
    return {"qMode": "S", "qDimensions": dims, "qMeasures": mesures, "qSuppressMissing": True, "qSuppressZero": False,
            "qColumnOrder": list(range(n)), "qInterColumnSortOrder": list(range(n)),
            "qInitialDataFetch": [{"qWidth": n, "qHeight": largeur}], **kw}


def kpi(code, fmt=NB2):
    libelle, expr = MESURES[code]
    return "kpi", libelle, cube([], [mesure(libelle, expr, fmt)], 1), {}


def barres(titre, dims, mesures, tri=None):
    hc = cube(dims, mesures, 500)
    if tri is not None:
        hc["qInterColumnSortOrder"] = tri
    return "barchart", titre, hc, {"orientation": "vertical", "dataPoint": {"showLabels": True}, "color": {"auto": True},
                                   "legend": {"show": False}, "dimensionAxis": {"show": "all", "dock": "near"}, "measureAxis": {"show": "all", "dock": "near"},
                                   "gridlines": {"auto": True}, "barGrouping": {"grouping": "grouped"}}


def tableau(titre, dims, mesures):
    hc = cube(dims, mesures, 100)
    hc["qInterColumnSortOrder"] = [len(dims)] + list(range(len(dims))) + list(range(len(dims) + 1, len(dims) + len(mesures)))
    return "table", titre, hc, {"totals": {"show": True, "position": "noTotals"}, "scrolling": {"horizontal": True}}


# feuille -> [(objet, col, row, colspan, rowspan)] sur une grille 24 x 12
FEUILLES = {
    "Vue régionale": [
        (kpi("R01", NB2), 0, 0, 8, 3), (kpi("R03"), 8, 0, 8, 3), (kpi("R02", PCT), 16, 0, 8, 3),
        (barres("Taux de recours 2023 par département", [dim("libelle_dep", "Département")], [mesure("Taux de recours 2023", TAUX)], [1, 0]), 0, 3, 12, 9),
        (barres("Passages par année", [dim("annee", "Année")], [mesure("Passages", "Sum(passages)", NB)]), 12, 3, 12, 9),
    ],
    "Territoires et rythme": [
        (kpi("R05"), 0, 0, 8, 3), (kpi("R06", PCT), 8, 0, 8, 3), (kpi("R08", NB), 16, 0, 8, 3),
        (barres("Indice par jour de la semaine (1 = journée moyenne)",
                [dim("=Dual(j_jour_semaine, j_num_jour_semaine)", "Jour", {"qSortByNumeric": 1})],
                [mesure("Indice", "Avg(j_nb_passages) / Avg(TOTAL j_nb_passages)")]), 0, 3, 12, 9),
        (barres("Journées de pic par département (2017-2023)", [dim("dep", "Département")], [mesure("Journées de pic", "Sum(j_pic)", NB)]), 12, 3, 12, 9),
    ],
    "Établissements (SAE 2023)": [
        (kpi("R09", NB), 0, 0, 12, 3), (kpi("R10", PCT), 12, 0, 12, 3),
        (tableau("Services d'urgence", [dim("etablissement", "Établissement"), dim("dep", "Dép."), dim("finess", "FINESS"), dim("type", "Type")],
                 [mesure("Passages", "Sum(PASSU)", NB), mesure("Taux d'hospitalisation", "Sum(hospitalisations) / Sum(PASSU)", PCT),
                  mesure("Part des 80 ans et plus", "Sum(part_80 * PASSU) / Sum(PASSU)", PCT)]), 0, 3, 24, 9),
    ],
}


def feuilles(m, doc):
    for o in m.appel(doc, "GetObjects", {"qTypes": ["sheet"]})["qList"]:
        if o["qInfo"]["qId"].startswith("p30-"):
            m.appel(doc, "DestroyObject", o["qInfo"]["qId"])
    for rang, (titre, objets) in enumerate(FEUILLES.items()):
        sid = f"p30-f{rang + 1}"
        cellules = [{"name": f"{sid}-o{i}", "type": t, "col": c, "row": r, "colspan": cs, "rowspan": rs}
                    for i, ((t, *_), c, r, cs, rs) in enumerate(objets)]
        f = m.appel(doc, "CreateObject", {"qInfo": {"qId": sid, "qType": "sheet"}, "qMetaDef": {"title": titre, "description": ""},
                                          "rank": rang, "columns": 24, "rows": 12, "cells": cellules,
                                          "qChildListDef": {"qData": {"title": "/title"}}})["qReturn"]["qHandle"]
        for i, ((t, nom, hc, extra), *_) in enumerate(objets):
            h = m.appel(f, "CreateChild", {"qInfo": {"qId": f"{sid}-o{i}", "qType": t}, "visualization": t, "title": nom,
                                           "showTitles": True, "qHyperCubeDef": hc, **extra})["qReturn"]["qHandle"]
            cube = m.appel(h, "GetLayout")["qLayout"]["qHyperCube"]
            page = cube["qDataPages"][0]["qMatrix"] if cube.get("qDataPages") else []
            erreur = cube.get("qError") or [c.get("qError") for c in cube.get("qMeasureInfo", []) if c.get("qError")]
            val = page[0][0]["qText"] if t == "kpi" and page else f"lignes={len(page)}"
            print(f"  {titre[:22]:22} {t:8} {nom[:45]:45} {val} {erreur or ''}")
    m.appel(doc, "DoSave")


if __name__ == "__main__":
    envoyer_fichiers()
    app = app_id()
    print("app", app)
    m = Moteur(app)
    doc = m.appel(-1, "OpenDoc", app)["qReturn"]["qHandle"]
    m.appel(doc, "SetScript", SCRIPT)
    ok = m.appel(doc, "DoReload", 0, False, False)["qReturn"]
    print("rechargement", "OK" if ok else "ÉCHEC")
    if not ok:
        raise SystemExit(1)
    m.appel(doc, "DoSave")
    recette(m, doc)
    feuilles(m, doc)
