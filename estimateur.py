"""Estimateur : le point d'entrée unique pour estimer un bien.

Il ne réentraîne rien : il charge les modèles sauvegardés par entraineur.py et
répond en une à deux secondes (le géocodage de l'adresse compris). C'est lui
qu'appellent la plateforme, les tests et la ligne de commande.

Usage :
    python estimateur.py --adresse "12 rue Blatin" --surface 23 --pieces 1 --dpe D
    python estimateur.py --vente 2025-804984 --version evaluation_2025
"""
import argparse
import json
import math
import random

import pandas as pd

import config as C
from modeles import modules
from modeles.MdV_A import ModeleA
from modeles.MdV_B import ModeleB
from modeles.MdV_actuel import ModeleActuel
from preprocessing import MdD_dvf
from preprocessing.jointure import Preparateur, construire_base


def _propre(x):
    if isinstance(x, dict):
        return {k: _propre(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_propre(v) for v in x]
    if hasattr(x, "item"):
        x = x.item()
    if isinstance(x, float):
        return None if math.isnan(x) else round(x, 4)
    return x


class Estimateur:
    def __init__(self, version="production"):
        d = C.ARTEFACTS / version
        if not d.exists():
            raise FileNotFoundError(f"{d} absent : lancer d'abord 'python entraineur.py'.")
        self.version = version
        self.actuel = ModeleActuel.charger(d)
        self.A = ModeleA.charger(d)
        self.B = ModeleB.charger(d)
        self.rapport = json.loads((d / "rapport.json").read_text())
        self._prep = None
        self._ventes = None

    @property
    def prep(self):                                        # chargé au premier bien saisi (~2 s)
        if self._prep is None:
            self._prep = Preparateur(ventes=self.actuel.ventes)
        return self._prep

    # ------------------------------------------------------------ entrées
    def estimer(self, surface, pieces, adresse=None, classe_dpe=None, neuf=False, n_dep=0, **kw):
        """Un bien saisi dans le formulaire -> le dictionnaire complet des restitutions."""
        bien = self.prep.decrire_bien(surface, pieces, adresse=adresse, classe_dpe=classe_dpe,
                                      neuf=neuf, n_dep=n_dep, **kw)
        return self.restituer(bien)

    @property
    def ventes(self):
        if self._ventes is None:
            base = construire_base()
            self._ventes = base.join(MdD_dvf.adresses().rename("adresse"), how="inner")
        return self._ventes

    def tirer_vente(self, graine=None):
        """Une vente réelle au hasard, que les modèles n'ont jamais vue.

        Avec les modèles d'évaluation (appris sur 2021-2024), on tire parmi les ventes
        2025 : l'écart entre l'estimation et le prix réel est alors honnête. On garde
        les ventes d'un seul appartement, comme un bien saisi dans le formulaire.
        """
        v = self.ventes
        fin = pd.Timestamp(self.A.periode[1])
        pool = v[(v["date"] > fin) & (v["n_appart"] == 1) & (v["n_dep"] <= 5)]
        if pool.empty:
            raise ValueError("Aucune vente postérieure à l'apprentissage : tirer avec les modèles d'évaluation.")
        return random.Random(graine).choice(list(pool.index))

    def estimer_vente(self, id_mutation):
        """Une vente DVF passée, décrite comme à l'apprentissage et estimée à sa date."""
        v = self.ventes if id_mutation in self.ventes.index else construire_base()
        if id_mutation not in v.index:
            raise ValueError(f"Vente inconnue : {id_mutation}")
        bien = v.loc[[id_mutation]].copy()
        bien["classe_dpe"] = None
        adresse = bien["adresse"].iloc[0] if "adresse" in bien else None
        bien.attrs["localisation"] = {"label": adresse, "source_parcelle": "parcelle de la vente (DVF)"}
        prix = float(bien["valeur"].iloc[0])
        res = self.restituer(bien)
        res["vente"] = {"id": id_mutation, "prix": prix, "date": res["bien"]["date"], "adresse": adresse,
                        "ecart_A": res["A"]["valeur"] / prix - 1, "ecart_B": res["B"]["valeur"] / prix - 1,
                        "dans_fourchette": res["A"]["p10"] <= prix <= res["A"]["p90"],
                        "taux_implicite": res["B"]["loyer_an"] / (prix + res["B"]["cout_dpe"])}
        res["prix_reel"] = prix
        return res

    # ------------------------------------------------------------ restitution
    def restituer(self, bien):
        b = bien.iloc[0]
        a = self.A.estimer(bien).iloc[0]
        expl = self.A.expliquer(bien)[0]
        vb = self.B.estimer(bien).iloc[0]
        act = self.actuel.estimer(bien).iloc[0]
        stress = modules.stress_test_dpe(vb["valeur_renove"], b["surface"], vb["loyer_an"], b.get("classe_dpe"))
        res = {
            "bien": {"surface": b["surface"], "pieces": b["pieces"], "lat": b["lat"], "lon": b["lon"],
                     "section": b["section"], "voie": b["voie"], "parcelle": (b["parcelles"] or "").split(";")[0] or None,
                     "classe_dpe": b.get("classe_dpe"), "neuf": bool(b["neuf"]), "n_dep": int(b["n_dep"]),
                     "date": str(pd.Timestamp(b["date"]).date()),
                     "localisation": bien.attrs.get("localisation", {}),
                     "donnees": {"dpe_immeuble": int(b["dpe_n"]), "passoires_immeuble": b["dpe_passoire"],
                                 "annee_immeuble": b["dpe_annee"], "revenu_carreau": b["revenu"],
                                 "batiment_trouve": bool(b.get("bdnb_trouve", False)),
                                 "annee_bdnb": b["bdnb_annee"], "etages": b["bdnb_niveaux"],
                                 "logements_batiment": b["bdnb_nb_log"], "lots_copro": b["bdnb_lots"]}},
            "A": {"valeur": a["valeur"], "pm2": a["pm2"], "p10": a["p10"], "p90": a["p90"], "q25": a["q25"],
                  "largeur": a["largeur"], "fiabilite": a["fiabilite"], "alpha": self.A.alpha,
                  "vers_A_bis": bool(a["vers_A_bis"]), "motif_A_bis": a["motif_A_bis"],
                  "hors_champ": bool(a["hors_champ"]), "explication": expl},
            "B": {"valeur": vb["valeur"], "pm2": vb["valeur"] / b["surface"], "loyer_m2": vb["loyer_m2"], "loyer_an": vb["loyer_an"],
                  "epoque": vb["epoque"], "section": vb["section"], "n_ventes_section": int(vb["n_ventes_section"]),
                  "source_taux": vb["source_taux"], "taux_base": vb["taux_base"], "coef_pieces": vb["coef_pieces"],
                  "taux_brut": vb["taux_brut"], "coef_biais": self.B.coef, "taux": vb["taux"],
                  "valeur_renove": vb["valeur_renove"], "cout_dpe": vb["cout_dpe"],
                  "proba_passoire": vb["proba_passoire"], "source_dpe": vb["source_dpe"],
                  "sensibilite": self.B.sensibilite(vb["loyer_an"], vb["cout_dpe"], vb["taux"])},
            "actuel": {"valeur": act["valeur"], "pm2": act["pm2"], "echelle": act["echelle"],
                       "n_comparables": int(act["n_comparables"])},
            "modules": {"stress_test_dpe": stress,
                        "realisation_A": modules.valeur_realisation(a["valeur"]),
                        "realisation_B": modules.valeur_realisation(vb["valeur"])},
            "comparaison": {"ecart_A_B": vb["valeur"] / a["valeur"] - 1,
                            "grand_ecart": abs(vb["valeur"] / a["valeur"] - 1) > 0.20,
                            "ecart_A_actuel": act["valeur"] / a["valeur"] - 1},
            "version_modele": {"version": self.version, "apprentissage": self.A.periode,
                               "date_entrainement": self.rapport.get("date_entrainement")},
        }
        return _propre(res)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--adresse")
    p.add_argument("--surface", type=float)
    p.add_argument("--pieces", type=float)
    p.add_argument("--dpe", help="classe DPE du logement (A à G), si connue")
    p.add_argument("--neuf", action="store_true")
    p.add_argument("--dependances", type=int, default=0)
    p.add_argument("--vente", help="id_mutation d'une vente DVF (démonstration)")
    p.add_argument("--version", default="production")
    a = p.parse_args()
    est = Estimateur(a.version)
    r = (est.estimer_vente(a.vente) if a.vente else
         est.estimer(a.surface, a.pieces, adresse=a.adresse, classe_dpe=a.dpe, neuf=a.neuf, n_dep=a.dependances))
    A, B = r["A"], r["B"]
    print(f"Modèle A : {A['valeur']:,.0f} €  (fourchette {A['p10']:,.0f} - {A['p90']:,.0f} €, fiabilité {A['fiabilite']})")
    if A["vers_A_bis"]:
        print(f"  -> revue par le gestionnaire (A bis) : {A['motif_A_bis']} ; valeur prudente Q25 {A['q25']:,.0f} €")
    print(f"Modèle B : {B['valeur']:,.0f} €  (loyer {B['loyer_an']:,.0f} €/an / taux {B['taux']:.2%})")
    print(f"Stress test DPE : {r['modules']['stress_test_dpe']['valeur_apres_normes']:,.0f} €")
    print(f"Modèle actuel : {r['actuel']['valeur']:,.0f} €  (échelle {r['actuel']['echelle']})")
    if "prix_reel" in r:
        print(f"Prix réel : {r['prix_reel']:,.0f} €")


if __name__ == "__main__":
    main()
