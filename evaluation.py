"""Les indicateurs communs aux trois modèles (mêmes définitions que dans l'étude de cas)."""
import numpy as np
import pandas as pd


def tableau_de_bord(estimation, reel):
    """MAE, MAPE, erreur médiane, part à +/- 10 % et +/- 20 %, biais médian (+ = surestime)."""
    estimation, reel = pd.Series(estimation).astype(float), pd.Series(reel).astype(float)
    ecart = (estimation.values - reel.values) / reel.values
    err = np.abs(ecart)
    return {"MAE (€)": round(float(np.abs(estimation.values - reel.values).mean())),
            "MAPE (%)": round(float(err.mean() * 100), 1),
            "Erreur médiane (%)": round(float(np.median(err) * 100), 1),
            "± 10 % (%)": round(float((err <= 0.10).mean() * 100), 1),
            "± 20 % (%)": round(float((err <= 0.20).mean() * 100), 1),
            "Biais médian (%)": round(float(np.median(ecart) * 100), 1)}


def fourchette(p10, p90, valeur, reel):
    """Couverture (part des prix réels dans la fourchette) et largeur médiane."""
    p10, p90, valeur, reel = map(lambda x: np.asarray(x, float), (p10, p90, valeur, reel))
    return {"Couverture (%)": round(float(((reel >= p10) & (reel <= p90)).mean() * 100), 1),
            "Largeur médiane (%)": round(float(np.median((p90 - p10) / valeur) * 100), 1)}


def par_groupe(estimation, reel, groupes):
    """MAPE et part à +/- 20 % par groupe (niveau de fiabilité, A bis...)."""
    err = (pd.Series(estimation, dtype=float) - reel).abs() / reel
    g = pd.Series(groupes, index=err.index)
    t = pd.DataFrame({"Part des ventes (%)": g.value_counts(normalize=True) * 100,
                      "MAPE (%)": err.groupby(g).mean() * 100,
                      "± 20 % (%)": (err <= 0.20).groupby(g).mean() * 100})
    return t.round(1)
