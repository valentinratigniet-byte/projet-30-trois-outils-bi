"""Génère le classeur Tableau (urgences_hdf.twb) : 5 sources CSV, 10 feuilles, 3 tableaux de bord.

Usage : python tableau/generer_twb.py   puis ouvrir le .twb dans Tableau Public.
"""
from pathlib import Path
from xml.sax.saxutils import quoteattr as q

ICI = Path(__file__).resolve().parent
DATA = (ICI.parent / "data").as_posix()

# Sources : nom -> (fichier, [(colonne, type, rôle)], [(nom calcul, légende, formule, type, format)])
DIM, MES = ("dimension", "nominal"), ("measure", "quantitative")
SOURCES = {
    "annuel": ("annuel_dep.csv",
               [("dep", "string", DIM), ("annee", "integer", ("dimension", "ordinal")), ("passages", "real", MES),
                ("population", "integer", MES), ("libelle_dep", "string", DIM)],
               [("taux", "Taux de recours (pour 10 000 hab.)", "10000 * SUM([passages]) / SUM([population])", "n#,##0.00"),
                ("evol", "Évolution 2019 → 2023",
                 "SUM(IF [annee] = 2023 THEN [passages] END) / SUM(IF [annee] = 2019 THEN [passages] END) - 1", "p0.00%")]),
    "jour": ("fait_passages_jour.csv",
             [("date", "date", ("dimension", "ordinal")), ("dep", "string", DIM), ("nb_passages", "real", MES),
              ("annee", "integer", ("dimension", "ordinal")), ("mois", "integer", ("dimension", "ordinal")),
              ("jour_semaine", "string", DIM), ("num_jour_semaine", "integer", ("dimension", "ordinal")),
              ("semaine", "date", ("dimension", "ordinal")), ("jour_pic", "boolean", DIM)],
             [("indice", "Indice (1 = journée moyenne)", "AVG([nb_passages]) / AVG({FIXED : AVG([nb_passages])})", "n#,##0.00"),
              ("jour", "Jour", "STR([num_jour_semaine]) + ' ' + [jour_semaine]", None),
              ("pics", "Journées de pic", "SUM(IIF([jour_pic], 1, 0))", "n#,##0")]),
    "hebdo": ("hebdo_epidemies.csv",
              [("dep", "string", DIM), ("semaine", "date", ("dimension", "ordinal")), ("passages", "real", MES),
               ("pathologie", "string", DIM), ("taux_passages", "real", MES), ("libelle_dep", "string", DIM)], []),
    "sae": ("dim_etablissement_sae.csv",
            [("finess", "string", DIM), ("etablissement", "string", DIM), ("dep", "string", DIM), ("type", "string", DIM)]
            + [(c, "real", MES) for c in ["PASSU", "dt80", "dt18", "dtMCO", "dtLS", "dtHAD", "dtEXT", "LIT_UHCD", "SEJ_UHCD", "part_80", "taux_hospit"]],
            [("hospit", "Taux d'hospitalisation pondéré",
              "SUM(IF NOT ISNULL([dtMCO]) THEN ZN([dtMCO]) + ZN([dtLS]) + ZN([dtHAD]) + ZN([dtEXT]) END) / SUM(IF NOT ISNULL([dtMCO]) THEN [PASSU] END)",
              "p0.00%")]),
    "carte": ("carte_taux_2023.csv",
              [("dep", "string", DIM), ("morceau", "integer", DIM), ("anneau", "integer", DIM), ("lon", "real", MES),
               ("lat", "real", MES), ("ordre", "integer", MES), ("forme", "string", DIM), ("taux_recours_2023", "real", MES),
               ("libelle_dep", "string", DIM)], []),
}
SEM = {}  # pas de fond de carte : le service de tuiles de Tableau est bloqué sur cette machine (interception SSL)


def ds_xml(nom, fichier, cols, calcs):
    rel = "".join(f"<column datatype='{t}' name='{c}' ordinal='{i}' />" for i, (c, t, _) in enumerate(cols))
    defs = "".join(
        f"<column datatype='{t}' name='[{c}]' role='{r[0]}' type='{r[1]}'"
        + (f" semantic-role='{SEM[c]}'" if c in SEM else "") + " />" for c, t, r in cols)
    defs += "".join(
        f"<column caption={q(leg)} datatype='{'string' if fmt is None else 'real'}' name='[c_{c}]' role='{'dimension' if fmt is None else 'measure'}' "
        f"type='{'nominal' if fmt is None else 'quantitative'}'" + (f" default-format='{fmt}'" if fmt else "")
        + f"><calculation class='tableau' formula={q(f)} /></column>" for c, leg, f, fmt in calcs)
    return (f"<datasource caption='{nom}' inline='true' name='federated.{nom}' version='18.1'>"
            f"<connection class='federated'><named-connections><named-connection caption='{nom}' name='textscan.{nom}'>"
            f"<connection class='textscan' directory='{DATA}' filename='{fichier}' password='' server='' /></named-connection></named-connections>"
            f"<relation connection='textscan.{nom}' name='{fichier}' table='[{fichier.replace('.', '#')}]' type='table'>"
            f"<columns character-set='UTF-8' header='yes' locale='en_US' separator=','>{rel}</columns></relation></connection>"
            f"{defs}<extract count='-1' enabled='true' units='records'><connection access_mode='readonly' author-locale='en_US' class='hyper' "
            f"dbname='{(ICI / 'extraits' / (nom + '.hyper')).as_posix()}' default-settings='hyper' schema='Extract' sslmode='' tablename='Extract' "
            f"update-time='12/05/2026 02:00:00 PM' username='tableau_internal_user'><relation name='Extract' table='[Extract].[Extract]' type='table' />"
            f"<refresh increment-key='' incremental-updates='false' /></connection></extract></datasource>")


# Instances : (source, champ, dérivation, préfixe, suffixe)
def inst(src, champ, deriv="None", pre="none", suf="nk"):
    return src, champ, deriv, pre, suf


def ref(i):
    src, champ, _, pre, suf = i
    return f"[federated.{src}].[{pre}:{champ}:{suf}]"


def feuille(nom, src, rows=(), cols=(), mark="Automatic", enc=(), filtres=(), agg=True, titre=None):
    """enc = [(canal, instance)], filtres = [(instance, valeurs)]"""
    toutes = [i for i in list(rows) + list(cols) + [e[1] for e in enc] + [f[0] for f in filtres]]
    cols_src = {c: (t, r) for c, t, r in SOURCES[src][1]}
    deps = ""
    for i in {i[1]: i for i in toutes}.values():
        champ = i[1]
        if champ in cols_src:
            t, r = cols_src[champ]
            deps += f"<column datatype='{t}' name='[{champ}]' role='{r[0]}' type='{r[1]}' />"
        else:  # calcul
            c, leg, f, fmt = next(x for x in SOURCES[src][2] if f"c_{x[0]}" == champ)
            deps += (f"<column caption={q(leg)} datatype='{'string' if fmt is None else 'real'}' name='[{champ}]' "
                     f"role='{'dimension' if fmt is None else 'measure'}' type='{'nominal' if fmt is None else 'quantitative'}'"
                     + (f" default-format='{fmt}'" if fmt else "") + f"><calculation class='tableau' formula={q(f)} /></column>")
    for i in {ref(i): i for i in toutes}.values():
        typ = "quantitative" if i[4] == "qk" else ("ordinal" if i[4] == "ok" else "nominal")
        deps += f"<column-instance column='[{i[1]}]' derivation='{i[2]}' name='[{i[3]}:{i[1]}:{i[4]}]' pivot='key' type='{typ}' />"
    filt = "".join(
        f"<filter class='categorical' column='{ref(i)}'><groupfilter function='union' user:ui-domain='database' user:ui-enumeration='inclusive' user:ui-marker='enumerate'>"
        + "".join(f"<groupfilter function='member' level='[{i[3]}:{i[1]}:{i[4]}]' member={q(v if v.isdigit() else chr(34) + v + chr(34))} />" for v in vals)
        + "</groupfilter></filter>" for i, vals in filtres)
    slices = "".join(f"<column>{ref(i)}</column>" for i, _ in filtres)
    encs = "".join(f"<{canal} column='{ref(i)}' />" for canal, i in enc)
    titre_xml = (f"<layout-options><title><formatted-text><run>{titre}</run></formatted-text></title></layout-options>"
                 if titre else "")
    return (f"<worksheet name={q(nom)}>{titre_xml}<table><view><datasources><datasource name='federated.{src}' /></datasources>"
            f"<datasource-dependencies datasource='federated.{src}'>{deps}</datasource-dependencies>{filt}"
            + (f"<slices>{slices}</slices>" if slices else "")
            + f"<aggregation value='{'true' if agg else 'false'}' /></view><style /><panes><pane><view><breakdown value='auto' /></view>"
            f"<mark class='{mark}' /><encodings>{encs}</encodings></pane></panes>"
            f"<rows>{' / '.join(ref(i) for i in rows)}</rows><cols>{' / '.join(ref(i) for i in cols)}</cols></table></worksheet>")


A2023 = (inst("annuel", "annee", pre="none", suf="ok"), ["2023"])
F = [
    feuille("Passages 2023", "annuel", mark="Text", enc=[("text", inst("annuel", "passages", "Sum", "sum", "qk"))], filtres=[A2023]),
    feuille("Taux de recours 2023", "annuel", mark="Text", enc=[("text", inst("annuel", "c_taux", "User", "usr", "qk"))], filtres=[A2023]),
    feuille("Évolution 2019-2023", "annuel", mark="Text", enc=[("text", inst("annuel", "c_evol", "User", "usr", "qk"))]),
    feuille("Passages par mois", "jour", rows=[inst("jour", "nb_passages", "Sum", "sum", "qk")],
            cols=[inst("jour", "date", "Month-Trunc", "tmn", "qk")], mark="Line", enc=[("color", inst("jour", "dep"))]),
    feuille("Taux de recours 2023 par département", "annuel", rows=[inst("annuel", "libelle_dep")],
            cols=[inst("annuel", "c_taux", "User", "usr", "qk")], mark="Bar", filtres=[A2023],
            enc=[("color", inst("annuel", "c_taux", "User", "usr", "qk")), ("text", inst("annuel", "c_taux", "User", "usr", "qk"))]),
    feuille("Indice par jour de la semaine", "jour", rows=[inst("jour", "c_indice", "User", "usr", "qk")],
            cols=[inst("jour", "c_jour")], mark="Bar"),
    feuille("Journées de pic par département", "jour", rows=[inst("jour", "c_pics", "User", "usr", "qk")],
            cols=[inst("jour", "dep")], mark="Bar"),
    feuille("Passages et épidémies par semaine", "hebdo",
            rows=[inst("hebdo", "passages", "Sum", "sum", "qk"), inst("hebdo", "taux_passages", "Avg", "avg", "qk")],
            cols=[inst("hebdo", "semaine", "Week-Trunc", "twk", "qk")], mark="Line",
            filtres=[(inst("hebdo", "pathologie"), ["bronchiolite"])]),
    feuille("Services d'urgence (SAE 2023)", "sae", rows=[inst("sae", "etablissement"), inst("sae", "dep")], mark="Text",
            enc=[("text", inst("sae", "PASSU", "Sum", "sum", "qk"))]),
    feuille("Taux d'hospitalisation pondéré", "sae", mark="Text", enc=[("text", inst("sae", "c_hospit", "User", "usr", "qk"))]),
]


def tdb(nom, titre, blocs):
    """blocs = [(feuille, x, y, w, h)] en unités 0-100000"""
    BLOCS.append(blocs)
    z, k = "", 3
    for f, x, y, w, h in blocs:
        if f in KPI:  # indicateur seul : libellé en zone texte, titre de feuille masqué (sinon il se replie lettre à lettre)
            z += (f"<zone h='6000' id='{k}' type-v2='text' w='{w}' x='{x}' y='{y}'><formatted-text><run fontsize='12'>{f}</run>"
                  f"</formatted-text></zone><zone h='{h - 6000}' id='{k + 1}' name={q(f)} show-title='false' w='{w}' x='{x}' y='{y + 6000}' />")
            k += 2
        else:
            z += f"<zone h='{h}' id='{k}' name={q(f)} w='{w}' x='{x}' y='{y}' />"
            k += 1
    return (f"<dashboard name={q(nom)}><style /><size maxheight='900' maxwidth='1600' minheight='900' minwidth='1600' /><zones>"
            f"<zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0'>"
            f"<zone h='7000' id='2' type-v2='text' w='100000' x='0' y='0'><formatted-text><run fontsize='18'>{titre}</run></formatted-text></zone>"
            f"{z}</zone></zones></dashboard>")


BLOCS = []
KPI = {"Passages 2023", "Taux de recours 2023", "Évolution 2019-2023", "Taux d'hospitalisation pondéré"}
D = [
    tdb("1. Vue régionale", "Urgences en Hauts-de-France : vue régionale (DREES, INSEE)",
        [("Passages 2023", 0, 8000, 33000, 20000), ("Taux de recours 2023", 33500, 8000, 33000, 20000),
         ("Évolution 2019-2023", 67000, 8000, 33000, 20000), ("Passages par mois", 0, 29000, 100000, 71000)]),
    tdb("2. Territoires", "Territoires : recours, saisonnalité, pics",
        [("Taux de recours 2023 par département", 0, 8000, 50000, 92000), ("Indice par jour de la semaine", 50500, 8000, 49500, 46000),
         ("Journées de pic par département", 50500, 54500, 49500, 45500)]),
    tdb("3. Épidémies et établissements", "Épidémies (ODISSE) et services d'urgence (SAE 2023)",
        [("Passages et épidémies par semaine", 0, 8000, 60000, 92000), ("Taux d'hospitalisation pondéré", 60500, 8000, 39500, 15000),
         ("Services d'urgence (SAE 2023)", 60500, 23500, 39500, 76500)]),
]

noms_f = [f.split("name=", 1)[1].split(">", 1)[0] for f in F]
noms_d = [d.split("name=", 1)[1].split(">", 1)[0] for d in D]
xml = ("<?xml version='1.0' encoding='utf-8' ?>\n"
       "<workbook source-build='2025.1.0 (20251.25.0213.1305)' source-platform='win' version='18.1' "
       "xmlns:user='http://www.tableausoftware.com/xml/user'><preferences /><datasources>"
       + "".join(ds_xml(n, *v) for n, v in SOURCES.items()) + "</datasources><worksheets>" + "".join(F)
       + "</worksheets><dashboards>" + "".join(D) + "</dashboards><windows>"
       + "".join(f"<window class='worksheet' name={n}><cards /></window>" for n in noms_f)
       + "".join(f"<window class='dashboard' maximized='true' name={n}><viewpoints>"
                 + "".join(f"<viewpoint name={q(f)} />" for f, *_ in blocs) + "</viewpoints><active id='-1' /></window>"
                 for n, blocs in zip(noms_d, BLOCS))
       + "</windows></workbook>")
if __name__ == "__main__":
    import sys
    (ICI / "urgences_hdf.twb").write_text(xml, encoding="utf-8")
    print("écrit", ICI / "urgences_hdf.twb", len(xml), "octets")
    if "--apercus" in sys.argv:  # variantes de contrôle : un tableau de bord au premier plan chacune
        for k, n in enumerate(noms_d):
            v = xml.replace("maximized='true' ", "")
            v = v.replace(f"<window class='dashboard' name={n}>", f"<window class='dashboard' maximized='true' name={n}>")
            (ICI / f"_apercu_{k + 1}.twb").write_text(v, encoding="utf-8")
