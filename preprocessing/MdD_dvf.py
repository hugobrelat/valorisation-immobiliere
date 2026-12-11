"""MdD_dvf : les ventes DVF géolocalisées (DGFiP), de la ligne brute à la vente d'appartement.

Une vente DVF s'étale sur plusieurs lignes (un appartement, une cave, un parking...)
qui répètent toutes le même prix. On regroupe donc par mutation : le prix une seule
fois, les surfaces additionnées. Repris de l'étape 0.
"""
import pandas as pd

import config as C

URL = "https://files.data.gouv.fr/geo-dvf/latest/csv/{an}/communes/{dep}/{insee}.csv"
TYPES = {"code_commune": str, "id_parcelle": str}


def charger_dvf(annees=C.ANNEES_DVF):
    """Les lignes DVF brutes. Un millésime absent du disque est téléchargé puis gardé."""
    dossier = C.DATA / "dvf"
    dossier.mkdir(parents=True, exist_ok=True)
    tables = []
    for an in annees:
        fichier = dossier / f"{C.INSEE}_{an}.csv"
        if fichier.exists():
            df = pd.read_csv(fichier, dtype=TYPES, low_memory=False)
        else:
            df = pd.read_csv(URL.format(an=an, dep=C.DEP, insee=C.INSEE), dtype=TYPES, low_memory=False)
            df.to_csv(fichier, index=False)
        tables.append(df)
    return pd.concat(tables, ignore_index=True)


def regrouper_mutations(dvf):
    """Une ligne par vente : prix une fois, surfaces et pièces des logements additionnées."""
    d = dvf[dvf["nature_mutation"].isin(C.NATURES)].copy()
    d["est_appart"] = d["type_local"] == "Appartement"
    d["est_maison"] = d["type_local"] == "Maison"
    d["est_dep"] = d["type_local"] == "Dépendance"
    d["est_local"] = d["type_local"].fillna("").str.startswith("Local")
    logement = d["est_appart"] | d["est_maison"]
    d["surf_logement"] = d["surface_reelle_bati"].where(logement, 0).fillna(0)   # une cave n'a pas de surface habitable
    d["pieces_logement"] = d["nombre_pieces_principales"].where(logement, 0).fillna(0)
    return d.groupby("id_mutation").agg(
        date=("date_mutation", "first"),
        nature=("nature_mutation", "first"),
        valeur=("valeur_fonciere", "first"),
        surface=("surf_logement", "sum"),
        pieces=("pieces_logement", "sum"),
        n_appart=("est_appart", "sum"),
        n_maison=("est_maison", "sum"),
        n_dep=("est_dep", "sum"),
        n_local=("est_local", "sum"),
        parcelles=("id_parcelle", lambda x: ";".join(sorted(set(x.dropna())))),
        lat=("latitude", "first"),
        lon=("longitude", "first"),
        voie=("adresse_nom_voie", "first"),
    )


def ventes_appartements(dvf=None, verifier=True):
    """Les ventes d'un ou deux appartements, nettoyées : la population des modèles A et B."""
    if dvf is None:
        dvf = charger_dvf()
    v = regrouper_mutations(dvf)
    a = v[v["n_appart"].between(1, 2) & (v["n_maison"] == 0) & (v["n_local"] == 0)]
    a = a[(a["valeur"] >= C.VALEUR_MIN) & (a["surface"] >= C.SURFACE_MIN)].copy()
    a["prix_m2"] = a["valeur"] / a["surface"]
    a = a[a["prix_m2"].between(C.PRIX_M2_MIN, C.PRIX_M2_MAX)]
    a = a.drop_duplicates(subset=["date", "valeur", "parcelles", "surface", "n_appart"])   # ventes saisies deux fois
    a = a[a["lat"].notna()].copy()                                                        # sans position, pas de quartier
    a["date"] = pd.to_datetime(a["date"])
    a["section"] = a["parcelles"].str.split(";").str[0].str[8:10]    # 63113000HS0123 -> HS
    if verifier and list(C.ANNEES_DVF) == list(range(2021, 2026)):
        assert len(a) == 9698, f"{len(a)} ventes au lieu de 9 698 : les fichiers DVF ont changé"
    return a


def mois_depuis_origine(dates):
    return (pd.to_datetime(dates) - pd.Timestamp(C.ORIGINE_MOIS)).dt.days / 30.44


# ------------------------------------------------------------------ adresses lisibles
TYPES_VOIE = {"RUE": "rue", "AV": "avenue", "BD": "boulevard", "ALL": "allée", "PL": "place", "IMP": "impasse",
              "SQ": "square", "CHE": "chemin", "CRS": "cours", "RTE": "route", "QU": "quai", "PASS": "passage",
              "RPT": "rond-point", "HAM": "hameau", "PTR": "petite rue", "PCH": "petit chemin"}
PETITS_MOTS = {"de", "du", "des", "la", "le", "les", "l", "d", "et", "en", "aux", "au", "sur", "sous"}
SUFFIXES = {"B": " bis", "T": " ter", "Q": " quater"}


def _voie_lisible(voie):
    """'AV DE LA REPUBLIQUE' -> 'avenue de la Republique' (sans accents, comme dans DVF)."""
    mots = str(voie).split()
    if not mots:
        return ""
    debut = [TYPES_VOIE[mots[0]]] if mots[0] in TYPES_VOIE else [mots[0].capitalize()]
    reste = [m.lower() if m.lower() in PETITS_MOTS else m.capitalize() for m in mots[1:]]
    return " ".join(debut + reste)


def adresses(dvf=None):
    """Adresse lisible de chaque vente ("27 rue Raynaud, 63000 Clermont-Ferrand"), indexée par id_mutation.

    Sert à présenter une vente passée comme un bien saisi : la plateforme remplit
    le formulaire avec son adresse. Les ventes sans numéro de rue sont écartées.
    """
    if dvf is None:
        dvf = charger_dvf()
    d = dvf.dropna(subset=["adresse_numero", "adresse_nom_voie"])
    d = d.assign(_ordre=d["type_local"] != "Appartement").sort_values("_ordre", kind="stable")
    d = d.drop_duplicates("id_mutation")                     # l'adresse de l'appartement d'abord
    num = d["adresse_numero"].astype(float).astype(int).astype(str)
    suf = d["adresse_suffixe"].map(lambda x: SUFFIXES.get(x, f" {x}") if isinstance(x, str) else "")
    cp = d["code_postal"].astype(float).astype(int).astype(str)
    texte = num + suf + " " + d["adresse_nom_voie"].map(_voie_lisible) + ", " + cp + " Clermont-Ferrand"
    return pd.Series(texte.values, index=d["id_mutation"].values, name="adresse")
