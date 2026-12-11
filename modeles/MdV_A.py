"""MdV_A : la valeur par les caractéristiques (gradient boosting, étapes 2 à 5 et 11).

Le modèle apprend, sur les ventes réelles, combien vaut chaque caractéristique d'un
appartement (surface, position, immeuble, DPE, revenu du quartier...). Il prédit un
prix au m², multiplié ensuite par la surface. En plus de la valeur :
- une fourchette P10 - P90 (80 % des prix réels doivent y tomber) ;
- un niveau de fiabilité, lu dans la largeur de cette fourchette ;
- une alerte "modèle A bis" si la fourchette est trop large (> alpha) ou le bien >= 100 m² ;
- l'explication du prix, variable par variable (réplique LightGBM, contributions SHAP).
"""
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

import config as C
from modeles.base import ModeleValorisation

LIBELLES = {
    "surface": "Surface", "pieces": "Nombre de pièces", "lat": "Position nord-sud", "lon": "Position est-ouest",
    "mois": "Date de la vente", "neuf": "Neuf (VEFA)", "n_dep": "Dépendances (cave, parking)",
    "n_appart": "Deux appartements", "dpe_n": "Nombre de DPE de l'immeuble",
    "dpe_eti": "Étiquette DPE moyenne de l'immeuble", "dpe_passoire": "Part de passoires dans l'immeuble",
    "dpe_annee": "Année de l'immeuble (selon les DPE)", "revenu": "Revenu du quartier",
    "bdnb_niveaux": "Étages du bâtiment", "bdnb_annee": "Année de construction",
    "bdnb_nb_log": "Logements du bâtiment", "bdnb_mur": "Matériau des murs", "bdnb_hauteur": "Hauteur du bâtiment",
    "bdnb_altitude": "Altitude du sol", "bdnb_emprise": "Emprise au sol", "bdnb_lots": "Lots de la copropriété",
    "bdnb_parkings": "Lots de parking", "bdnb_dist_mh": "Distance au monument historique le plus proche",
    "bdnb_perim_mh": "Périmètre de monument historique", "bdnb_qpv": "Quartier prioritaire",
    "bdnb_social": "Part de logements sociaux", "logement_fg": "Logement classé F ou G",
}


class ModeleA(ModeleValorisation):
    nom = "Modèle A (caractéristiques)"
    fichier = "MdV_A"

    def __init__(self, variables=None, reglages=None):
        self.variables = list(variables or C.VARIABLES_A)
        self.reglages = dict(reglages or C.REGLAGES_A)
        self.categorielles = [v for v in C.CATEGORIELLES_A if v in self.variables] or None
        self.alpha = None                                  # fixé par l'entraîneur (80e centile des largeurs)

    def _hgb(self, **perte):
        return HistGradientBoostingRegressor(**perte, **self.reglages, categorical_features=self.categorielles,
                                             random_state=C.GRAINE)

    def entrainer(self, ventes, avec_explication=True):
        X, y = ventes[self.variables], ventes["prix_m2"]   # on apprend le prix AU M²
        self.central = self._hgb(loss="absolute_error").fit(X, y)          # la médiane conditionnelle (P50)
        self.quantiles = {k: self._hgb(loss="quantile", quantile=q).fit(X, y) for k, q in C.QUANTILES.items()}
        self.explicateur = None
        if avec_explication:                               # réplique LightGBM : seule à donner les contributions exactes
            self.explicateur = lgb.LGBMRegressor(objective="l1", learning_rate=self.reglages["learning_rate"],
                                                 n_estimators=self.reglages["max_iter"],
                                                 num_leaves=self.reglages["max_leaf_nodes"],
                                                 random_state=C.GRAINE, verbose=-1).fit(X, y)
        self.periode = (str(ventes["date"].min().date()), str(ventes["date"].max().date()))
        self.n_ventes = len(ventes)
        return self

    def estimer(self, biens):
        X, s = biens[self.variables], biens["surface"].values
        out = pd.DataFrame(index=biens.index)
        out["pm2"] = self.central.predict(X)
        out["valeur"] = out["pm2"] * s
        for k, m in self.quantiles.items():
            out[k] = m.predict(X) * s
        out["p10"] = np.minimum(out["p10"], out["valeur"])   # une fourchette contient toujours sa valeur centrale
        out["p90"] = np.maximum(out["p90"], out["valeur"])
        out["largeur"] = (out["p90"] - out["p10"]) / out["valeur"]
        bas, haut = C.SEUILS_FIABILITE
        out["fiabilite"] = pd.cut(out["largeur"], [0, bas, haut, np.inf],
                                  labels=["Élevée", "Moyenne", "Faible"]).astype(str)
        trop_large = out["largeur"] > (self.alpha if self.alpha is not None else np.inf)
        grand = biens["surface"] >= C.SURFACE_A_BIS
        out["vers_A_bis"] = trop_large | grand
        out["motif_A_bis"] = np.select([trop_large & grand, trop_large, grand],
                                       ["fourchette trop large et grande surface (100 m² ou plus)", "fourchette trop large",
                                        "grande surface (100 m² ou plus)"], "")
        out["hors_champ"] = biens["n_appart"] >= 2       # ventes de deux lots : erreur de 38 à 56 %, à signaler
        return out

    def expliquer(self, biens, n=6):
        """Pour chaque bien : prix de base, contributions des n variables les plus fortes, reste, total (€)."""
        if self.explicateur is None:
            raise ValueError("Modèle entraîné sans explication.")
        X = biens[self.variables]
        contrib = self.explicateur.predict(X, pred_contrib=True)
        fiches = []
        for i, s in enumerate(biens["surface"].values):
            parts = pd.Series(contrib[i, :-1] * s, index=self.variables)
            parts = parts.reindex(parts.abs().sort_values(ascending=False).index)
            fiches.append({
                "base": float(contrib[i, -1] * s),
                "contributions": [{"variable": v, "libelle": LIBELLES.get(v, v), "euros": float(e)}
                                  for v, e in parts.head(n).items()],
                "autres": float(parts.iloc[n:].sum()),
                "total": float(contrib[i].sum() * s),
            })
        return fiches

    def importance(self, ventes):
        """Effet moyen de chaque variable sur le prix au m² (moyenne des |contributions|)."""
        c = self.explicateur.predict(ventes[self.variables], pred_contrib=True)[:, :-1]
        return pd.Series(np.abs(c).mean(axis=0), index=self.variables).sort_values(ascending=False)

    @staticmethod
    def valeur_A_bis(q50, fiche, ajustements):
        """Modèle A bis (hypothèse) : Q50 x produit des (1 + ajustement des critères cochés), plafonné à +/- 30 %."""
        facteur = np.prod([1 + ajustements.get(k, 0.0) * v for k, v in fiche.items()])
        return q50 * float(np.clip(facteur, 1 - C.PLAFOND_A_BIS, 1 + C.PLAFOND_A_BIS))
