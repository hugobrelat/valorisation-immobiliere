"""MdV_B : la valeur par le revenu (capitalisation, étape 6).

Valeur B = loyer OLL au m² x surface x 12
           / (taux du quartier x coefficient des pièces x correction du biais)
           - coût DPE attendu

- Le taux du quartier est le rendement brut médian (loyer / prix) des ventes de la
  section cadastrale ; sous 15 ventes, on prend celui de la ville.
- Le coefficient des pièces : un studio rapporte plus qu'un T4.
- La correction du biais se mesure sur la dernière année apprise, sans regarder
  l'année testée : on refait le modèle avec les années d'avant et on lit son biais.
- Coût DPE attendu = probabilité que le logement soit une passoire x (travaux + loyers perdus).
  La probabilité est la part de passoires dans l'immeuble quand la classe du logement
  est inconnue (toutes les ventes passées) ; 1 si le logement est classé F ou G, 0 s'il
  est classé de A à E. Avec une classe F ou G, la valeur B rejoint donc le stress test.
"""
import numpy as np
import pandas as pd

import config as C
from modeles.base import ModeleValorisation


def _taux(ventes):
    r = ventes["loyer_an"] / ventes["valeur"]
    ville = r.median()
    par_pieces = r.groupby(ventes["cle_p"]).median()
    return {"ville": float(ville),
            "coef_pieces": (par_pieces / ville).to_dict(),
            "nb_section": ventes.groupby("section").size().to_dict(),
            "taux_section": r.groupby(ventes["section"]).median().to_dict()}


def cout_dpe(part_passoires, surface, loyer_an):
    return part_passoires * (C.TRAVAUX_M2 * surface + loyer_an / 12 * C.MOIS_PERDUS)


def proba_passoire(biens):
    """Probabilité que le logement soit F ou G, et d'où elle vient.

    La classe saisie l'emporte sur la part de passoires de l'immeuble : on ne garde
    une espérance que si l'on ne sait rien du logement.
    """
    immeuble = biens["dpe_passoire"].fillna(0).astype(float)
    if "classe_dpe" not in biens:
        return immeuble.values, np.full(len(biens), "immeuble", dtype=object)
    classe = biens["classe_dpe"].fillna("").astype(str).str.upper()
    passoire, connue = classe.isin(["F", "G"]), classe.isin(list("ABCDEFG"))
    proba = np.where(passoire, 1.0, np.where(connue, 0.0, immeuble))
    return proba, np.where(connue, "logement", "immeuble").astype(object)


class ModeleB(ModeleValorisation):
    nom = "Modèle B (revenu)"
    fichier = "MdV_B"

    def entrainer(self, ventes):
        self.params = _taux(ventes)
        derniere = int(ventes["date"].dt.year.max())
        avant = ventes[ventes["date"].dt.year < derniere]
        annee = ventes[ventes["date"].dt.year == derniere]
        B = self._valoriser(annee, _taux(avant), coef=1.0)["valeur"]
        self.biais = float(((B - annee["valeur"]) / annee["valeur"]).median())
        self.coef = 1 + self.biais                         # B surestimait de x % : on relève le taux de x %
        self.annee_biais = derniere
        self.periode = (str(ventes["date"].min().date()), str(ventes["date"].max().date()))
        return self

    @staticmethod
    def _valoriser(biens, p, coef):
        out = pd.DataFrame(index=biens.index)
        assez = biens["section"].map(lambda s: p["nb_section"].get(s, 0) >= C.MIN_VENTES_QUARTIER)
        out["taux_base"] = [p["taux_section"][s] if ok else p["ville"] for s, ok in zip(biens["section"], assez)]
        out["source_taux"] = np.where(assez, "quartier", "ville")
        out["coef_pieces"] = biens["cle_p"].map(p["coef_pieces"]).values
        out["taux_brut"] = out["taux_base"] * out["coef_pieces"]
        out["taux"] = out["taux_brut"] * coef
        out["loyer_m2"], out["loyer_an"] = biens["loyer_m2"].values, biens["loyer_an"].values
        out["valeur_renove"] = out["loyer_an"] / out["taux"]
        out["proba_passoire"], out["source_dpe"] = proba_passoire(biens)
        out["cout_dpe"] = cout_dpe(out["proba_passoire"].values, biens["surface"].values, out["loyer_an"])
        out["valeur"] = out["valeur_renove"] - out["cout_dpe"]
        return out

    def estimer(self, biens):
        out = self._valoriser(biens, self.params, self.coef)
        out["section"] = biens["section"].values
        out["epoque"] = biens["cle_e"].values
        out["n_ventes_section"] = biens["section"].map(lambda s: self.params["nb_section"].get(s, 0)).values
        return out

    def sensibilite(self, loyer_an, cout, taux, ecarts=(-0.01, -0.005, 0, 0.005, 0.01)):
        """Valeur B si le taux bouge de +/- 0,5 et +/- 1 point (la relation est convexe)."""
        return [{"taux": taux + e, "valeur": loyer_an / (taux + e) - cout} for e in ecarts]
