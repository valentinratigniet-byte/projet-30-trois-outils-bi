"""Génère le classeur Tableau (urgences_hdf.twb) : 5 sources, 3 tableaux de bord à la charte « Petrol & Ambre ».

Usage : python tableau/generer_twb.py [--apercus]   puis ouvrir le .twb dans Tableau Public.
Mise en page inspirée des « Visualisations du jour » consacrées aux urgences (panneau latéral, cartes KPI avec écart
et mini-courbe, barres grises avec un seul point fort en ambre, carte de chaleur) et des rapports Power BI du portfolio.
"""
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr as q

ICI = Path(__file__).resolve().parent
DATA = (ICI.parent / "data").as_posix()

# Charte Petrol & Ambre (brand/palette.md)
PETROLE, PROFOND, CLAIR, AMBRE = "#137A8B", "#0C5563", "#A9CCD3", "#E4A93C"
ENCRE, ARDOISE, BORDURE, FOND, BLANC = "#1C2733", "#5E6B7A", "#DCE2E8", "#F4F6F8", "#FFFFFF"
HAUSSE, BAISSE = "#D9534F", "#2FA36B"  # aux urgences, une hausse des passages = pression accrue

DIM, MES, ORD = ("dimension", "nominal"), ("measure", "quantitative"), ("dimension", "ordinal")
T23, T19 = "[annee] = 2023", "[annee] = 2019"
TAUX_DEP = f"{{FIXED [libelle_dep] : 10000 * SUM(IF {T23} THEN [passages] END) / SUM(IF {T23} THEN [population] END)}}"
EVOL_FX = f"MIN({{FIXED : SUM(IF {T23} THEN [passages] END)}}) / MIN({{FIXED : SUM(IF {T19} THEN [passages] END)}}) - 1"
FLECHES = "p▲ +0.00%;▼ -0.00%"

# Sources : nom -> (fichier, [(colonne, type, rôle)], [(calcul, légende, formule, format | None = texte)])
# Couleurs : dégradés numériques (degrade=) ; les palettes catégorielles écrites en XML sont ignorées par Tableau Public.
SOURCES = {
    "annuel": ("annuel_dep.csv",
               [("dep", "string", DIM), ("annee", "integer", ORD), ("passages", "real", MES),
                ("population", "integer", MES), ("libelle_dep", "string", DIM)],
               [("passages_2023", "Passages 2023", f"SUM(IF {T23} THEN [passages] END)", "n#,##0"),
                ("taux_2023", "Taux de recours 2023", f"10000 * SUM(IF {T23} THEN [passages] END) / SUM(IF {T23} THEN [population] END)", "n#,##0.00"),
                ("taux", "Taux de recours (pour 10 000 hab.)", "10000 * SUM([passages]) / SUM([population])", "n#,##0.00"),
                ("evol", "Évolution 2019 → 2023", "SUM(IF [annee] = 2023 THEN [passages] END) / SUM(IF [annee] = 2019 THEN [passages] END) - 1", "p0.00%"),
                ("sens", "Hausse (1) ou baisse (0)", "IIF(SUM(IF [annee] = 2023 THEN [passages] END) / SUM(IF [annee] = 2019 THEN [passages] END) - 1 >= 0, 1, 0)", "n0"),
                ("evol_hausse", "Hausse vs 2019", f"IF {EVOL_FX} >= 0 THEN {EVOL_FX} END", FLECHES),
                ("evol_baisse", "Baisse vs 2019", f"IF {EVOL_FX} < 0 THEN {EVOL_FX} END", FLECHES),
                ("taux_dep", "Taux de recours 2023 du département", TAUX_DEP, "n#,##0.00"),
                ("rang", "Le plus élevé (1) ou non (0)", f"IF {TAUX_DEP} = {{FIXED : MAX({TAUX_DEP})}} THEN 1 ELSE 0 END", "n0"),
                ("taux_max", "Taux le plus élevé", f"MAX({TAUX_DEP})", "n#,##0.00"),
                ("dep_max", "Département au taux le plus élevé", f"MAX(IF {TAUX_DEP} = {{FIXED : MAX({TAUX_DEP})}} THEN [libelle_dep] END)", None),
                ("evol_62", "Évolution Pas-de-Calais",
                 f"MIN({{FIXED : SUM(IF {T23} AND [dep] = '62' THEN [passages] END)}}) / MIN({{FIXED : SUM(IF {T19} AND [dep] = '62' THEN [passages] END)}}) - 1",
                 FLECHES)],
               ),
    "jour": ("fait_passages_jour.csv",
             [("date", "date", ORD), ("dep", "string", DIM), ("nb_passages", "real", MES), ("annee", "integer", ORD),
              ("mois", "integer", ORD), ("jour_semaine", "string", DIM), ("num_jour_semaine", "integer", ORD),
              ("semaine", "date", ORD), ("jour_pic", "boolean", DIM)],
             [("indice", "Indice (1 = journée moyenne)", "AVG([nb_passages]) / AVG({FIXED : AVG([nb_passages])})", "n#,##0.00"),
              ("pics", "Journées de pic", "SUM(IIF([jour_pic], 1, 0))", "n#,##0"),
              ("indice_lundi", "Indice du lundi", "AVG(IF [jour_semaine] = 'lundi' THEN [nb_passages] END) / AVG([nb_passages])", "n#,##0.00")],
             ),
    "hebdo": ("hebdo_epidemies.csv",
              [("dep", "string", DIM), ("semaine", "date", ORD), ("passages", "real", MES), ("pathologie", "string", DIM),
               ("taux_passages", "real", MES), ("libelle_dep", "string", DIM)],
              [("patho", "Code pathologie", "CASE [pathologie] WHEN 'bronchiolite' THEN 0 WHEN 'grippe' THEN 1 ELSE 2 END", "n0")]),
    "sae": ("dim_etablissement_sae.csv",
            [("finess", "string", DIM), ("etablissement", "string", DIM), ("dep", "string", DIM), ("type", "string", DIM)]
            + [(c, "real", MES) for c in ["PASSU", "dt80", "dt18", "dtMCO", "dtLS", "dtHAD", "dtEXT", "LIT_UHCD", "SEJ_UHCD", "part_80", "taux_hospit"]],
            [("hospit", "Taux d'hospitalisation pondéré",
              "SUM(IF NOT ISNULL([dtMCO]) THEN ZN([dtMCO]) + ZN([dtLS]) + ZN([dtHAD]) + ZN([dtEXT]) END) / SUM(IF NOT ISNULL([dtMCO]) THEN [PASSU] END)",
              "p0.00%"),
             ("services", "Services d'urgence", "COUNTD([finess] + [type])", "n#,##0"),
             ("part80", "Part des 80 ans et plus", "SUM([dt80]) / SUM([PASSU])", "p0.0%")]),
    "carte": ("carte_taux_2023.csv",
              [("dep", "string", DIM), ("morceau", "integer", DIM), ("anneau", "integer", DIM), ("lon", "real", MES),
               ("lat", "real", MES), ("ordre", "integer", ORD), ("forme", "string", DIM), ("taux_recours_2023", "real", MES),
               ("libelle_dep", "string", DIM)], []),
}


def col_calc(c, leg, f, fmt):
    texte = fmt is None
    return (f"<column caption={q(leg)} datatype='{'string' if texte else 'real'}' name='[c_{c}]' "
            f"role='{'dimension' if texte else 'measure'}' type='{'nominal' if texte else 'quantitative'}'"
            + (f" default-format={q(fmt)}" if fmt else "") + f"><calculation class='tableau' formula={q(f)} /></column>")


def ds_xml(nom, fichier, cols, calcs):
    rel = "".join(f"<column datatype='{t}' name='{c}' ordinal='{i}' />" for i, (c, t, _) in enumerate(cols))
    defs = "".join(f"<column datatype='{t}' name='[{c}]' role='{r[0]}' type='{r[1]}' />" for c, t, r in cols)
    defs += "".join(col_calc(*c) for c in calcs)
    return (f"<datasource caption='{nom}' inline='true' name='federated.{nom}' version='18.1'>"
            f"<connection class='federated'><named-connections><named-connection caption='{nom}' name='textscan.{nom}'>"
            f"<connection class='textscan' directory='{DATA}' filename='{fichier}' password='' server='' /></named-connection></named-connections>"
            f"<relation connection='textscan.{nom}' name='{fichier}' table='[{fichier.replace('.', '#')}]' type='table'>"
            f"<columns character-set='UTF-8' header='yes' locale='en_US' separator=','>{rel}</columns></relation></connection>"
            f"{defs}<extract count='-1' enabled='true' units='records'><connection access_mode='readonly' author-locale='en_US' class='hyper' "
            f"dbname='{(ICI / 'extraits' / (nom + '.hyper')).as_posix()}' default-settings='hyper' schema='Extract' sslmode='' tablename='Extract' "
            f"update-time='12/05/2026 02:00:00 PM' username='tableau_internal_user'><relation name='Extract' table='[Extract].[Extract]' type='table' />"
            f"<refresh increment-key='' incremental-updates='false' /></connection></extract>"
            + "<layout dim-ordering='alphabetic' dim-percentage='0.5' measure-ordering='alphabetic' measure-percentage='0.4' show-structure='false' />"
            + "</datasource>")


# Instances : (source, champ, dérivation, préfixe, suffixe)
def inst(src, champ, deriv="None", pre="none", suf="nk"):
    return src, champ, deriv, pre, suf


def usr(src, calc):
    return inst(src, f"c_{calc}", "User", "usr", "qk")


def ref(i):
    src, champ, _, pre, suf = i
    return f"[federated.{src}].[{pre}:{champ}:{suf}]"


def run(texte, taille=10, couleur=ENCRE, gras=False):
    return (f"<run{' bold=' + q('true') if gras else ''} fontcolor='{couleur}' fontname='Tableau Book' fontsize='{taille}'>"
            f"{escape(texte)}</run>")


def br():
    return "<run>Æ&#10;</run>"


def champ_label(i):
    return escape(f"<{ref(i)}>")


def feuille(nom, src, rows=(), cols=(), mark="Automatic", enc=(), filtres=(), agg=True, titre=None, label=None,
            couleur=PETROLE, etiquettes=False, cacher_axes=(), tri=None, fond=None, degrade=None):
    """enc = [(canal, instance)], filtres = [(instance, valeurs)], label = contenu <formatted-text>, tri = (dimension, mesure, sens),
    degrade = (instance, [couleurs]) : couleur continue, chaque couleur tombe exactement sur une valeur si les codes sont 0, 1, 2…"""
    toutes = list(rows) + list(cols) + [e[1] for e in enc] + [f[0] for f in filtres] + ([tri[0], tri[1]] if tri else [])
    cols_src = {c: (t, r) for c, t, r in SOURCES[src][1]}
    deps = ""
    for i in {i[1]: i for i in toutes}.values():
        if i[1] in cols_src:
            t, r = cols_src[i[1]]
            deps += f"<column datatype='{t}' name='[{i[1]}]' role='{r[0]}' type='{r[1]}' />"
        else:
            deps += col_calc(*next(x for x in SOURCES[src][2] if f"c_{x[0]}" == i[1]))
    for i in {ref(i): i for i in toutes}.values():
        typ = "quantitative" if i[4] == "qk" else ("ordinal" if i[4] == "ok" else "nominal")
        deps += f"<column-instance column='[{i[1]}]' derivation='{i[2]}' name='[{i[3]}:{i[1]}:{i[4]}]' pivot='key' type='{typ}' />"
    filt = "".join(
        f"<filter class='categorical' column='{ref(i)}'><groupfilter function='union' user:ui-domain='database' user:ui-enumeration='inclusive' user:ui-marker='enumerate'>"
        + "".join(f"<groupfilter function='member' level='[{i[3]}:{i[1]}:{i[4]}]' member={q(v if v.isdigit() else chr(34) + v + chr(34))} />" for v in vals)
        + "</groupfilter></filter>" for i, vals in filtres)
    tri_xml = f"<sort class='computed' column='{ref(tri[0])}' direction='{tri[2]}' using='{ref(tri[1])}' />" if tri else ""
    slices = "".join(f"<column>{ref(i)}</column>" for i, _ in filtres)
    encs = "".join(f"<{canal} column='{ref(i)}' />" for canal, i in enc)
    runs = "".join(run(t_, 11, c_, True) for t_, c_ in ([(titre, PROFOND)] if isinstance(titre, str) else titre or []))
    titre_xml = f"<layout-options><title><formatted-text>{runs}</formatted-text></title></layout-options>" if titre else ""
    axes = "".join(f"<format attr='display' class='0' field='{ref(i)}' scope='{s}' value='false' />" for i, s in cacher_axes)
    titres_vides = "".join(f"<format attr='title' class='0' field='{ref(i)}' scope='{sc}' value='' />"
                           for i, sc in [(r, "rows") for r in rows if r[4] == "qk"] + [(c, "cols") for c in cols if c[4] == "qk"])
    style_table = (f"<style><style-rule element='worksheet'><format attr='font-family' value='Tableau Book' /><format attr='color' value='{ARDOISE}' />"
                   "<format attr='display-field-labels' scope='cols' value='false' /><format attr='display-field-labels' scope='rows' value='false' /></style-rule>"
                   "<style-rule element='zeroline'><format attr='line-visibility' value='off' /></style-rule>"
                   + (f"<style-rule element='axis'>{axes}{titres_vides}</style-rule>" if axes or titres_vides else "")
                   + (f"<style-rule element='table'><format attr='background-color' value='{fond}' /></style-rule>" if fond else "")
                   + (f"<style-rule element='mark'><encoding attr='color' field='{ref(degrade[0])}' type='custom-interpolated'>"
                      "<color-palette custom='true' name='' type='ordered-sequential'>"
                      + "".join(f"<color>{c}</color>" for c in degrade[1]) + "</color-palette></encoding></style-rule>" if degrade else "")
                   + "</style>")
    style_pane = (f"<style><style-rule element='mark'><format attr='mark-color' value='{couleur}' />"
                  + ("<format attr='mark-labels-show' value='true' /><format attr='mark-labels-cull' value='true' />" if etiquettes else "")
                  + "</style-rule><style-rule element='pane'><format attr='minwidth' value='-1' /><format attr='maxwidth' value='-1' /></style-rule></style>")
    lab = f"<customized-label><formatted-text>{label}</formatted-text></customized-label>" if label else ""
    return (f"<worksheet name={q(nom)}>{titre_xml}<table><view><datasources><datasource name='federated.{src}' /></datasources>"
            f"<datasource-dependencies datasource='federated.{src}'>{deps}</datasource-dependencies>{filt}{tri_xml}"
            + (f"<slices>{slices}</slices>" if slices else "")
            + f"<aggregation value='{'true' if agg else 'false'}' /></view>{style_table}<panes><pane><view><breakdown value='auto' /></view>"
            f"<mark class='{mark}' /><encodings>{encs}</encodings>{lab}{style_pane}</pane></panes>"
            f"<rows>{' / '.join(ref(i) for i in rows)}</rows><cols>{' / '.join(ref(i) for i in cols)}</cols></table></worksheet>")


def kpi(nom, src, valeur, libelle, contexte, hausse=None, baisse=None, filtres=()):
    """Carte KPI : libellé, grande valeur, écart fléché (rouge si hausse, vert si baisse) et ligne de contexte."""
    enc = [("text", valeur)] + [("text", i) for i in (hausse, baisse) if i]
    lab = run(libelle.upper(), 9, ARDOISE, True) + br() + f"<run bold='true' fontcolor='{PETROLE}' fontname='Tableau Book' fontsize='24'>{champ_label(valeur)}</run>" + br()
    if hausse:
        lab += f"<run fontcolor='{HAUSSE}' fontname='Tableau Book' fontsize='10'>{champ_label(hausse)}</run>"
    if baisse:
        lab += f"<run fontcolor='{BAISSE}' fontname='Tableau Book' fontsize='10'>{champ_label(baisse)}</run>"
    lab += run(("  " if (hausse or baisse) else "") + contexte, 9, ARDOISE)
    return feuille(nom, src, mark="Automatic", enc=enc, filtres=filtres, label=lab.replace("<run", "<run fontalignment='0'"), etiquettes=True)


def mini_courbe(nom, src, annee, mesure, couleur=CLAIR):
    return feuille(nom, src, rows=[mesure], cols=[annee], mark="Area", couleur=couleur,
                   cacher_axes=[(mesure, "rows"), (annee, "cols")])


A2023 = (inst("annuel", "annee", suf="ok"), ["2023"])
ANNEE_C = inst("annuel", "annee", "None", "none", "qk")  # année en continu (axe masqué) pour les mini-courbes
BRONCHIO = (inst("hebdo", "pathologie"), ["bronchiolite"])
TAUX_C = inst("carte", "taux_recours_2023", "Avg", "avg", "qk")
SEQ = ("#EAF1F2", CLAIR, PETROLE, PROFOND)
RANG = inst("annuel", "c_rang", "Avg", "avg", "qk")
PATHO = inst("hebdo", "c_patho", "Avg", "avg", "qk")
LAT, LON = inst("carte", "lat", "Avg", "avg", "qk"), inst("carte", "lon", "Avg", "avg", "qk")
F = [
    # Page 1
    kpi("K Passages 2023", "annuel", usr("annuel", "passages_2023"), "Passages aux urgences 2023", "vs 2019",
        hausse=usr("annuel", "evol_hausse"), baisse=usr("annuel", "evol_baisse")),
    kpi("K Taux 2023", "annuel", usr("annuel", "taux_2023"), "Taux de recours 2023", "pour 10 000 habitants"),
    kpi("K Évolution", "annuel", usr("annuel", "evol"), "Évolution 2019 → 2023", "région, années complètes"),
    kpi("K Pics", "jour", usr("jour", "pics"), "Journées de pic", "au-dessus du 99e centile, 2017-2023"),
    mini_courbe("S Passages", "annuel", ANNEE_C, inst("annuel", "passages", "Sum", "sum", "qk")),
    mini_courbe("S Taux", "annuel", ANNEE_C, usr("annuel", "taux")),
    feuille("Passages par mois", "jour", rows=[inst("jour", "nb_passages", "Sum", "sum", "qk")], cols=[inst("jour", "date", "Month-Trunc", "tmn", "qk")],
            mark="Area", titre="Passages mensuels, 5 départements (le creux de 2020 = confinements)", couleur=PETROLE),
    feuille("Taux par département", "annuel", rows=[inst("annuel", "libelle_dep")], cols=[usr("annuel", "taux")], mark="Bar",
            filtres=[A2023], enc=[("color", RANG), ("text", usr("annuel", "taux"))], etiquettes=True, degrade=(RANG, [CLAIR, AMBRE]),
            titre="Taux de recours 2023 par département", cacher_axes=[(usr("annuel", "taux"), "cols")],
            tri=(inst("annuel", "libelle_dep"), usr("annuel", "taux"), "DESC")),
    # Page 2
    kpi("K Taux max", "annuel", usr("annuel", "taux_max"), "Recours le plus élevé", "pour 10 000 hab. : Aisne"),
    kpi("K Pas-de-Calais", "annuel", usr("annuel", "evol_62"), "Pas-de-Calais", "évolution des passages 2019 → 2023"),
    kpi("K Lundi", "jour", usr("jour", "indice_lundi"), "Indice du lundi", "jour le plus chargé (1 = moyenne)"),
    kpi("K Pics 2", "jour", usr("jour", "pics"), "Journées de pic", "26 par département, 2017-2023"),
    feuille("Carte", "carte", rows=[LAT], cols=[LON], mark="Polygon", titre="Taux de recours 2023 (pour 10 000 hab.)",
            enc=[("color", TAUX_C), ("path", inst("carte", "ordre", suf="ok")), ("lod", inst("carte", "forme")),
                 ("lod", inst("carte", "libelle_dep"))], degrade=(TAUX_C, SEQ), cacher_axes=[(LAT, "rows"), (LON, "cols")]),
    feuille("Chaleur jour x mois", "jour", rows=[inst("jour", "jour_semaine")], cols=[inst("jour", "date", "Month", "mn", "ok")], mark="Square",
            enc=[("color", usr("jour", "indice")), ("text", usr("jour", "indice"))], etiquettes=True,
            titre="Saisonnalité : indice par jour et par mois (1 = journée moyenne)", degrade=(usr("jour", "indice"), ("#F4F8F9", "#D5E7EA", CLAIR, "#6FAFBB")),
            tri=(inst("jour", "jour_semaine"), inst("jour", "num_jour_semaine", "Min", "min", "qk"), "ASC")),
    feuille("Évolution par département", "annuel", rows=[inst("annuel", "libelle_dep")], cols=[usr("annuel", "evol")], mark="Bar",
            enc=[("color", usr("annuel", "sens")), ("text", usr("annuel", "evol"))], etiquettes=True, degrade=(usr("annuel", "sens"), [BAISSE, HAUSSE]),
            titre=[("Évolution des passages 2019 → 2023 : ", PROFOND), ("hausse", HAUSSE), (" · ", ARDOISE), ("baisse", BAISSE)],
            cacher_axes=[(usr("annuel", "evol"), "cols")], tri=(inst("annuel", "libelle_dep"), usr("annuel", "evol"), "DESC")),
    # Page 3
    kpi("K Services", "sae", usr("sae", "services"), "Services d'urgence", "SAE 2023, 5 départements"),
    kpi("K Hospit", "sae", usr("sae", "hospit"), "Taux d'hospitalisation", "pondéré par les passages"),
    kpi("K 80 ans", "sae", usr("sae", "part80"), "Patients de 80 ans et plus", "part des passages"),
    feuille("Passages hebdomadaires", "hebdo", rows=[inst("hebdo", "passages", "Sum", "sum", "qk")], cols=[inst("hebdo", "semaine", "Week-Trunc", "twk", "qk")],
            mark="Area", filtres=[BRONCHIO], titre="Passages hebdomadaires, région"),
    feuille("Épidémies", "hebdo", rows=[inst("hebdo", "taux_passages", "Avg", "avg", "qk")], cols=[inst("hebdo", "semaine", "Week-Trunc", "twk", "qk")],
            mark="Line", enc=[("color", PATHO), ("lod", inst("hebdo", "pathologie"))],
            degrade=(PATHO, [PETROLE, ARDOISE, AMBRE]),
            titre=[("Épidémies, passages pour 100 000 : ", PROFOND), ("bronchiolite", PETROLE), (" · ", ARDOISE), ("grippe", ARDOISE), (" · ", ARDOISE), ("gastro", AMBRE)]),
    feuille("Services", "sae", rows=[inst("sae", "etablissement")], cols=[inst("sae", "PASSU", "Sum", "sum", "qk")], mark="Bar", couleur=CLAIR,
            enc=[("text", inst("sae", "PASSU", "Sum", "sum", "qk")), ("tooltip", usr("sae", "hospit"))], etiquettes=True,
            titre="Passages par établissement (2023)", cacher_axes=[(inst("sae", "PASSU", "Sum", "sum", "qk"), "cols")],
            tri=(inst("sae", "etablissement"), inst("sae", "PASSU", "Sum", "sum", "qk"), "DESC")),
]

# ---------- Tableaux de bord : tout est flottant, en pixels sur 1600 x 900 ----------
# Contenu arrêté à x = 1560 : Tableau Public agrandit le rendu d'environ 1 %, une marge de 20 px serait coupée.
W, H = 1600, 900
PAGES = ["1. Vue régionale", "2. Territoires", "3. Épidémies et établissements"]


def u(px, total):
    return round(px * 100000 / total)


class Tdb:
    def __init__(self):
        self.z, self.k, self.vues = "", 2, []

    def zone(self, x, y, w, h, corps="", fond=None, bord=None, epais=1, **attrs):
        st = ""
        if fond or bord:
            st = "<zone-style>" + (f"<format attr='background-color' value='{fond}' />" if fond else "") + (
                f"<format attr='border-color' value='{bord}' /><format attr='border-style' value='solid' /><format attr='border-width' value='{epais}' />"
                if bord else "") + "</zone-style>"
        a = "".join(f" {k.replace('_', '-')}={q(str(v))}" for k, v in attrs.items())
        self.z += f"<zone h='{u(h, H)}' id='{self.k}'{a} w='{u(w, W)}' x='{u(x, W)}' y='{u(y, H)}'>{corps}{st}</zone>"
        self.k += 1

    def carte(self, x, y, w, h, bord=BORDURE, epais=1, fond=BLANC):
        self.zone(x, y, w, h, fond=fond, bord=bord, epais=epais, type_v2="empty")

    def texte(self, x, y, w, h, runs, fond=None):
        self.zone(x, y, w, h, f"<formatted-text>{runs}</formatted-text>", fond=fond, type_v2="text")

    def vue(self, nom, x, y, w, h, titre=True):
        self.vues.append(nom)
        self.zone(x, y, w, h, name=nom, **({} if titre else {"show_title": "false"}))


def tdb(nom, titre, sous_titre, construire):
    t = Tdb()
    t.texte(0, 0, W, H, "", fond=FOND)  # fond pleine largeur : sans lui, Tableau étire le contenu jusqu'au bord droit
    # Panneau latéral pétrole : titre, navigation, sources
    t.texte(0, 0, 230, H, "", fond=PROFOND)
    t.texte(14, 24, 212, 90, run("URGENCES", 11, CLAIR, True) + br() + run("Hauts-de-France", 14, BLANC, True) + br() + run("2017-2023 · 5 dép.", 9, CLAIR))
    nav = "".join(run(("●  " if p == nom else "○  ") + p.split(". ", 1)[1], 11, AMBRE if p == nom else BLANC, p == nom) + br() for p in PAGES)
    t.texte(18, 150, 200, 110, run("PAGES (onglets)", 8, CLAIR, True) + br() + nav)
    t.texte(18, 640, 200, 240, run("SOURCES", 8, CLAIR, True) + br() + run("DREES : passages quotidiens", 9, BLANC) + br()
            + run("INSEE : population", 9, BLANC) + br() + run("ODISSE : épidémies", 9, BLANC) + br() + run("SAE 2023 : 64 services", 9, BLANC) + br() + br()
            + run("Recette : 10 chiffres contrôlés", 8, CLAIR) + br() + run("dans Tableau, Data Studio et Qlik", 8, CLAIR) + br() + br()
            + run("Portfolio data · projet 30", 8, CLAIR))
    t.texte(260, 10, 1300, 74, run(titre, 18, PROFOND, True) + br() + run(sous_titre, 10, ARDOISE))
    construire(t)
    return t, (f"<dashboard name={q(nom)}><style><style-rule element='table'><format attr='background-color' value='{FOND}' /></style-rule></style>"
               f"<size maxheight='{H}' maxwidth='{W}' minheight='{H}' minwidth='{W}' /><zones>"
               f"<zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0'>{t.z}</zone></zones></dashboard>")


def rangee_kpi(t, kpis, y=90, h=128):
    n, x0, larg = len(kpis), 260, 1300
    w = (larg - 16 * (n - 1)) / n
    for i, (f, spark) in enumerate(kpis):
        x = x0 + i * (w + 16)
        t.carte(x, y, w, h, bord=AMBRE if i == 0 else BORDURE, epais=2 if i == 0 else 1)
        t.vue(f, x + 14, y + 10, w - 28, h - 20, titre=False)
        if spark:
            t.vue(spark, x + w * 0.66, y + 48, w * 0.34 - 14, h - 62, titre=False)


def bloc(t, f, x, y, w, h):
    t.carte(x, y, w, h)
    t.vue(f, x + 10, y + 8, w - 20, h - 16)


def p1(t):
    rangee_kpi(t, [("K Passages 2023", "S Passages"), ("K Taux 2023", "S Taux"), ("K Évolution", None), ("K Pics", None)])
    bloc(t, "Passages par mois", 260, 236, 830, 646)
    bloc(t, "Taux par département", 1106, 236, 454, 646)


def p2(t):
    rangee_kpi(t, [("K Taux max", None), ("K Pas-de-Calais", None), ("K Lundi", None), ("K Pics 2", None)])
    bloc(t, "Carte", 260, 236, 560, 646)
    bloc(t, "Chaleur jour x mois", 836, 236, 724, 400)
    bloc(t, "Évolution par département", 836, 652, 724, 230)


def p3(t):
    rangee_kpi(t, [("K Services", None), ("K Hospit", None), ("K 80 ans", None)])
    bloc(t, "Passages hebdomadaires", 260, 236, 820, 316)
    bloc(t, "Épidémies", 260, 566, 820, 316)
    bloc(t, "Services", 1096, 236, 464, 646)


TDB = [tdb(PAGES[0], "Vue régionale", "Passages aux urgences et taux de recours, Hauts-de-France", p1),
       tdb(PAGES[1], "Territoires et rythme", "Où et quand les urgences sont les plus sollicitées", p2),
       tdb(PAGES[2], "Épidémies et établissements", "Vagues épidémiques et 64 services d'urgence (SAE 2023)", p3)]

noms_f = [f.split("name=", 1)[1].split(">", 1)[0] for f in F]
xml = ("<?xml version='1.0' encoding='utf-8' ?>\n"
       "<workbook locale='fr_FR' source-build='2025.1.0 (20251.25.0213.1305)' source-platform='win' version='18.1' "
       "xmlns:user='http://www.tableausoftware.com/xml/user'><preferences />"
       f"<style><style-rule element='gridline'><format attr='line-visibility' value='off' /></style-rule>"
       f"<style-rule element='all'><format attr='font-family' value='Tableau Book' /><format attr='color' value='{ENCRE}' /></style-rule></style><datasources>"
       + "".join(ds_xml(n, *v) for n, v in SOURCES.items()) + "</datasources><worksheets>" + "".join(F)
       + "</worksheets><dashboards>" + "".join(d for _, d in TDB) + "</dashboards><windows>"
       + "".join(f"<window class='worksheet' hidden='true' name={n}><cards /></window>" for n in noms_f)
       + "".join(f"<window class='dashboard' maximized='true' name={q(n)}><viewpoints>"
                 + "".join(f"<viewpoint name={q(f)}><zoom type='{'fit-width' if f == 'Services' else 'entire-view'}' /></viewpoint>" for f in t.vues) + "</viewpoints><active id='-1' /></window>"
                 for n, (t, _) in zip(PAGES, TDB))
       + "</windows></workbook>")

if __name__ == "__main__":
    import sys
    (ICI / "urgences_hdf.twb").write_text(xml, encoding="utf-8")
    print("écrit", ICI / "urgences_hdf.twb", len(xml), "octets")
    if "--apercus" in sys.argv:  # variantes de contrôle : un tableau de bord au premier plan chacune
        for k, n in enumerate(PAGES):
            v = xml.replace("maximized='true' ", "")
            v = v.replace(f"<window class='dashboard' name={q(n)}>", f"<window class='dashboard' maximized='true' name={q(n)}>")
            (ICI / f"_apercu_{k + 1}.twb").write_text(v, encoding="utf-8")
