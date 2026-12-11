"""MdV_actuel : l'outil d'estimation de départ, reproduit pour servir de référence (étape 1).

Médiane pondérée des prix au m² des ventes comparables, à la première échelle qui
en compte au moins trois : même rue à moins de 150 m, puis quartier (700 m), puis
commune. Une vente de trois ans pèse moitié moins qu'une vente d'aujourd'hui.
"""
import unicodedata

import numpy as np
import pandas as pd

import config as C
from modeles.base import ModeleValorisation

VIDES = {"rue", "avenue", "av", "boulevard", "bd", "place", "pl", "chemin", "che", "impasse", "imp",
         "allee", "route", "rte", "quai", "cours", "square", "sente", "passage", "villa", "voie",
         "de", "du", "des", "la", "le", "les", "l", "d", "saint", "st"}


def mots(voie):
    """Les mots qui distinguent une rue (comme _memes_mots dans dvf.py)."""
    t = unicodedata.normalize("NFKD", str(voie).lower())
    t = "".join(c if c.isalnum() else " " for c in t if not unicodedata.combining(c))
    return frozenset(m for m in t.split() if m not in VIDES)


def metres(lat1, lon1, lat2, lon2):
    k = np.cos(np.radians((lat1 + lat2) / 2))
    return np.hypot((lon2 - lon1) * k * 111320, (lat2 - lat1) * 110540)


def mediane_ponderee(prix, w):
    prix, w = np.asarray(prix, float), np.asarray(w, float)
    ordre = np.argsort(prix)
    prix, w = prix[ordre], w[ordre]
    cumul = np.cumsum(w)
    moitie = w.sum() / 2
    i = np.searchsorted(cumul, moitie)
    if np.isclose(cumul[i], moitie) and i + 1 < len(prix):
        return (prix[i] + prix[i + 1]) / 2
    return prix[i]


class ModeleActuel(ModeleValorisation):
    nom = "Modèle actuel (comparables)"
    fichier = "MdV_actuel"

    def entrainer(self, ventes):
        self.ventes = ventes[["date", "lat", "lon", "voie", "prix_m2", "parcelles"]].copy()
        self.mots = self.ventes["voie"].map(mots).values
        # La date de référence ne change pas la médiane : tous les poids sont multipliés par la même constante
        age = (ventes["date"].max() - self.ventes["date"]).dt.days / 365.25
        self.poids = (0.5 ** (age / C.DEMI_VIE)).values
        return self

    def _un_bien(self, lat, lon, voie):
        d = metres(lat, lon, self.ventes["lat"].values, self.ventes["lon"].values)
        mv = mots(voie)
        meme_rue = np.fromiter((bool(m & mv) for m in self.mots), bool, len(self.mots))
        for echelle, masque in (("rue", (d <= C.RAYON_RUE) & meme_rue),
                                ("quartier", d <= C.RAYON_QUARTIER),
                                ("commune", d >= 0)):
            if masque.sum() >= C.ASSEZ_COMPARABLES:
                break
        pm2 = mediane_ponderee(self.ventes["prix_m2"].values[masque], self.poids[masque])
        return echelle, int(masque.sum()), pm2

    def estimer(self, biens):
        res = [self._un_bien(b.lat, b.lon, b.voie) for b in biens.itertuples()]
        out = pd.DataFrame(res, index=biens.index, columns=["echelle", "n_comparables", "pm2"])
        out["valeur"] = out["pm2"] * biens["surface"]
        return out
