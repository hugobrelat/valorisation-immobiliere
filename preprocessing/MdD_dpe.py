"""MdD_dpe : les diagnostics de performance énergétique (ADEME).

Deux informations différentes :
- les DPE de l'immeuble : tous les DPE à moins de 25 m (étape 3) ;
- le DPE du logement vendu lui-même, classe F ou G ou non (étape 11). Pour les
  ventes passées, il a été retrouvé par l'adresse BAN, le numéro et la surface ;
  pour un bien à estimer, le client le connaît (il est obligatoire pour vendre ou louer).
"""
import warnings

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

import config as C

URL = "https://data.ademe.fr/data-fair/api/v1/datasets/dpe03existant/lines"
CHAMPS = ("numero_dpe,date_etablissement_dpe,etiquette_dpe,annee_construction,"
          "periode_construction,surface_habitable_logement,numero_etage_appartement,"
          "adresse_ban,_geopoint")
ETIQUETTES = {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6, "G": 7}
MILIEU = {"avant 1948": 1930, "1948-1974": 1961, "1975-1977": 1976, "1978-1982": 1980,
          "1983-1988": 1985, "1989-2000": 1995, "2001-2005": 2003, "2006-2012": 2009,
          "2013-2021": 2017, "après 2021": 2023}


def telecharger_dpe():
    """Tous les DPE d'appartements de la commune, page par page (API ADEME, sans clé)."""
    import requests
    params = {"qs": f'code_insee_ban:"{C.INSEE}" AND type_batiment:"appartement"',
              "size": 10000, "select": CHAMPS}
    lignes, url = [], URL
    while url:
        r = requests.get(url, params=params if url == URL else None, timeout=120)
        r.raise_for_status()
        page = r.json()
        lignes += page["results"]
        url = page.get("next")
    dpe = pd.DataFrame(lignes)
    (C.DATA / "dpe").mkdir(parents=True, exist_ok=True)
    dpe.to_csv(C.DATA / "dpe" / f"dpe_{C.INSEE}.csv", index=False)
    return dpe


def charger_dpe():
    """Les DPE avec position, étiquette chiffrée (A = 1 ... G = 7), passoire et année."""
    fichier = C.DATA / "dpe" / f"dpe_{C.INSEE}.csv"
    dpe = pd.read_csv(fichier, low_memory=False) if fichier.exists() else telecharger_dpe()
    dpe = dpe[dpe["_geopoint"].notna()].copy()
    dpe[["lat", "lon"]] = dpe["_geopoint"].str.split(",", expand=True).astype(float)
    dpe["eti"] = dpe["etiquette_dpe"].map(ETIQUETTES)
    dpe["passoire"] = dpe["eti"] >= 6
    annee = pd.to_numeric(dpe["annee_construction"], errors="coerce")
    dpe["annee"] = annee.fillna(dpe["periode_construction"].map(MILIEU))   # sinon le milieu de la période
    return dpe.dropna(subset=["eti", "annee"])


def en_metres(lat, lon):
    """Coordonnées planes approchées en mètres, suffisantes à l'échelle d'une ville."""
    k = np.cos(np.radians(45.78))
    return np.c_[np.asarray(lon) * k * 111320, np.asarray(lat) * 110540]


class DpeImmeuble:
    """Index spatial des DPE : on le construit une fois, on l'interroge pour chaque bien."""

    def __init__(self, dpe=None):
        self.dpe = charger_dpe() if dpe is None else dpe
        self.arbre = cKDTree(en_metres(self.dpe["lat"].values, self.dpe["lon"].values))
        self.eti = self.dpe["eti"].values
        self.passoire = self.dpe["passoire"].values
        self.annee = self.dpe["annee"].values

    def decrire(self, lat, lon, rayon=C.RAYON_DPE):
        """dpe_n, dpe_eti, dpe_passoire, dpe_annee pour chaque point (vides si aucun DPE)."""
        voisins = self.arbre.query_ball_point(en_metres(lat, lon), r=rayon)
        return pd.DataFrame({
            "dpe_n": [len(v) for v in voisins],
            "dpe_eti": [self.eti[v].mean() if v else np.nan for v in voisins],
            "dpe_passoire": [self.passoire[v].mean() if v else np.nan for v in voisins],
            "dpe_annee": [np.median(self.annee[v]) if v else np.nan for v in voisins],
        })


def logement_fg_ventes():
    """Classe F ou G du logement vendu (1/0, vide si son DPE n'a pas été retrouvé), étape 11."""
    f = C.DATA / "etape11" / "04_dpe_logement_adresse.csv"
    if not f.exists():                                 # fichier de l'étude, non publié (une ligne par vente)
        warnings.warn("DPE des logements vendus absent : logement_fg reste vide pour les ventes passées "
                      "(le modèle A se comporte alors comme la version à 26 variables).")
        return pd.Series(dtype=float, name="logement_fg")
    return pd.read_csv(f, index_col="id_mutation")["logement_fg2"].rename("logement_fg")


def logement_fg_bien(classe):
    if not classe or str(classe).upper() not in ETIQUETTES:
        return np.nan                                  # inconnue : le modèle s'en passe
    return 1.0 if str(classe).upper() in ("F", "G") else 0.0
