"""MdD_loyers : la grille des loyers de l'observatoire local (OLL, ANIL).

Loyer médian hors charges, en €/m² par mois, selon le nombre de pièces et l'époque
de construction. Un fichier CSV publié une fois par an. Repris de l'étape 6.
"""
import pandas as pd

import config as C

EPOQUES = ["1. Avant 1946", "2. Entre 1946-1970", "3. Entre 1971-1990",
           "4. Entre 1991-2005", "5. Après 2005", "Ensemble"]


def grille_oll(annee=C.ANNEE_OLL):
    o = pd.read_csv(C.DATA / "loyers" / f"oll_{annee}.csv", sep=";", encoding="latin-1",
                    decimal=",", low_memory=False)
    o = o[(o["Observatory"] == C.OBSERVATOIRE_OLL) & (o["Type_habitat"] == "Appartement")
          & o["anciennete_locataire_homogene"].isna()]
    o = o.assign(epoque=o["epoque_construction_homogene"].fillna("Ensemble"))
    grille = o.pivot_table(index="nombre_pieces_homogene", columns="epoque",
                           values="loyer_median", aggfunc="first")
    assert grille.shape == (4, 6), "grille OLL inattendue : vérifier le fichier publié"
    return grille


def cle_pieces(p):
    return "Appart 4P+" if p >= 4 else f"Appart {int(max(p, 1))}P"


def cle_epoque(annee):
    """L'année de l'immeuble (médiane des DPE voisins) donne la colonne ; inconnue -> "Ensemble"."""
    if pd.isna(annee):
        return "Ensemble"
    if annee < 1946:
        return "1. Avant 1946"
    if annee <= 1970:
        return "2. Entre 1946-1970"
    if annee <= 1990:
        return "3. Entre 1971-1990"
    if annee <= 2005:
        return "4. Entre 1991-2005"
    return "5. Après 2005"


def ajouter_loyers(t, grille=None):
    """Ajoute cle_p, cle_e, loyer_m2 et loyer_an (loyer brut annuel) à une table de biens."""
    grille = grille_oll() if grille is None else grille
    t = t.copy()
    t["cle_p"] = t["pieces"].map(cle_pieces)
    t["cle_e"] = t["dpe_annee"].map(cle_epoque)
    t["loyer_m2"] = [grille.loc[p, e] for p, e in zip(t["cle_p"], t["cle_e"])]
    t["loyer_an"] = t["loyer_m2"] * t["surface"] * 12
    return t
