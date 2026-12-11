"""Jointure : assemble les modèles de données en une table prête pour les modèles.

- construire_base() : les 9 698 ventes d'appartements 2021-2025 avec les 27 variables
  du modèle A et les colonnes du modèle B (loyer, section). Mise en cache.
- Preparateur.decrire_bien() : la même ligne pour un bien à estimer, à partir de
  l'adresse et des réponses du formulaire. Les deux chemins appellent les mêmes
  fonctions MdD_*, ce qui garantit qu'un bien est décrit comme les ventes apprises.
"""
from datetime import date

import numpy as np
import pandas as pd

import config as C
from preprocessing import MdD_adresse, MdD_bdnb, MdD_dpe, MdD_dvf, MdD_filosofi, MdD_loyers

CACHE_BASE = C.CACHE / "base_ventes.pkl"


def construire_base(force=False, verifier=True):
    """Toutes les ventes, toutes les variables. Relit le cache sauf si force=True."""
    if CACHE_BASE.exists() and not force:
        return pd.read_pickle(CACHE_BASE)
    if force and MdD_bdnb.CACHE_MURS.exists():
        MdD_bdnb.CACHE_MURS.unlink()                       # les codes des murs sont refixés sur les ventes

    a = MdD_dvf.ventes_appartements(verifier=verifier)
    a["mois"] = MdD_dvf.mois_depuis_origine(a["date"])
    a["neuf"] = (a["nature"] != "Vente").astype(int)

    dpe = MdD_dpe.DpeImmeuble()
    a[C.VARIABLES_DPE] = dpe.decrire(a["lat"], a["lon"]).set_index(a.index)
    a["revenu"] = MdD_filosofi.revenu(a["lat"], a["lon"])
    a = a.join(MdD_bdnb.Bdnb().decrire(a["parcelles"].values, index=a.index))
    a["logement_fg"] = MdD_dpe.logement_fg_ventes().reindex(a.index)
    a = MdD_loyers.ajouter_loyers(a)

    if verifier:
        assert round((a["dpe_n"] > 0).mean() * 100, 1) == 78.3, "DPE de l'immeuble : couverture inattendue"
        assert a["bdnb_trouve"].mean() > 0.95, "BDNB : trop de ventes sans bâtiment"
        assert a["loyer_m2"].notna().all()
    C.CACHE.mkdir(exist_ok=True)
    a.to_pickle(CACHE_BASE)
    return a


class Preparateur:
    """Charge une fois les sources (DPE, BDNB, revenus, loyers) pour décrire des biens à la volée."""

    def __init__(self, ventes=None):
        self.ventes = ventes                               # pour le repli parcelle hors ligne
        self.dpe = MdD_dpe.DpeImmeuble()
        self.bdnb = MdD_bdnb.Bdnb()
        self.revenus = MdD_filosofi.charger_revenus()
        self.grille = MdD_loyers.grille_oll()

    def decrire_bien(self, surface, pieces, adresse=None, classe_dpe=None, neuf=False, n_dep=0,
                     date_estimation=None, lat=None, lon=None, parcelle=None, voie=None):
        """Une ligne au format de construire_base(). Donner l'adresse, ou bien lat/lon/parcelle/voie."""
        loc = {}
        if adresse:
            loc = MdD_adresse.localiser(adresse, ventes=self.ventes)
            lat, lon, parcelle, voie = loc["lat"], loc["lon"], loc["parcelle"], loc["voie"]
        if lat is None or lon is None:
            raise ValueError("Il faut une adresse, ou une latitude et une longitude.")

        d = pd.Timestamp(date_estimation or date.today())
        b = pd.DataFrame(index=["bien"])
        b["date"], b["nature"] = d, "Vente en l'état futur d'achèvement" if neuf else "Vente"
        b["surface"], b["pieces"] = float(surface), float(pieces)
        b["lat"], b["lon"] = float(lat), float(lon)
        b["mois"] = MdD_dvf.mois_depuis_origine(b["date"])
        b["neuf"], b["n_dep"], b["n_appart"] = int(bool(neuf)), int(n_dep), 1
        b["parcelles"], b["voie"] = parcelle or "", voie or ""
        b["section"] = parcelle[8:10] if parcelle else None

        b[C.VARIABLES_DPE] = self.dpe.decrire([lat], [lon]).values
        b["revenu"] = MdD_filosofi.revenu([lat], [lon], self.revenus)
        bat = self.bdnb.decrire([parcelle or ""], index=["bien"])
        b = b.join(bat)
        b["logement_fg"] = MdD_dpe.logement_fg_bien(classe_dpe)
        b["classe_dpe"] = (classe_dpe or "").upper() or None
        b = MdD_loyers.ajouter_loyers(b, self.grille)
        b.attrs["localisation"] = loc
        return b
