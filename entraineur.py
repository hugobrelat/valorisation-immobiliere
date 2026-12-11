"""Entraîneur : prépare les données, entraîne les trois modèles, mesure, sauvegarde.

À relancer à chaque publication de DVF (avril et octobre) ou de la grille OLL.

Deux jeux d'artefacts :
- artefacts/evaluation_2025 : appris sur 2021-2024, mesuré sur les 1 838 ventes 2025
  qu'il n'a jamais vues. Il reproduit les chiffres de l'étude de cas ;
- artefacts/production : appris sur toutes les ventes, c'est lui que la plateforme utilise.

Le seuil alpha du modèle A bis suit toujours la même règle : le 80e centile des largeurs
de fourchette de la dernière année, estimée par un modèle qui ne l'a pas vue.

Usage :
    python entraineur.py                  # évaluation puis production
    python entraineur.py --evaluation     # évaluation seule
    python entraineur.py --recalculer     # reconstruit aussi la table des ventes
"""
import argparse
import json
import time

import numpy as np
import pandas as pd

import config as C
import evaluation as E
from modeles.MdV_A import ModeleA
from modeles.MdV_B import ModeleB
from modeles.MdV_actuel import ModeleActuel
from preprocessing.jointure import construire_base

EXEMPLE = "2025-804984"          # le studio de 23 m² du centre, vendu 56 900 € en 2025 (fil rouge de l'étude)


def journal(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def calculer_alpha(base, annee):
    """80e centile des largeurs de l'année `annee`, avec un modèle appris sur les années d'avant."""
    tr, te = base[base["date"].dt.year < annee], base[base["date"].dt.year == annee]
    m = ModeleA().entrainer(tr, avec_explication=False)
    return round(float(np.quantile(m.estimer(te)["largeur"], C.CENTILE_ALPHA)), 2)


def evaluer(base):
    """Apprend avant ANNEE_TEST, mesure sur ANNEE_TEST. Renvoie (modèles, rapport, estimations du test)."""
    train = base[base["date"].dt.year < C.ANNEE_TEST]
    test = base[base["date"].dt.year == C.ANNEE_TEST]
    reel = test["valeur"]
    journal(f"Évaluation : {len(train)} ventes apprises, {len(test)} ventes {C.ANNEE_TEST} à estimer")

    journal(f"Seuil alpha : largeurs {C.ANNEE_TEST - 1} estimées par un modèle appris avant")
    alpha = calculer_alpha(base, C.ANNEE_TEST - 1)

    journal("Modèle actuel (comparables)")
    actuel = ModeleActuel().entrainer(train)
    e_act = actuel.estimer(test)

    journal("Modèle A : P50, P10, Q25, P90 et réplique LightGBM")
    A = ModeleA().entrainer(train)
    A.alpha = alpha
    e_A = A.estimer(test)

    journal("Modèle B : taux par quartier et correction du biais")
    B = ModeleB().entrainer(train)
    e_B = B.estimer(test)

    rapport = {
        "periode_apprentissage": A.periode, "annee_test": C.ANNEE_TEST, "n_test": len(test),
        "indicateurs": {"Modèle actuel": E.tableau_de_bord(e_act["valeur"], reel),
                        "Modèle A": E.tableau_de_bord(e_A["valeur"], reel),
                        "Modèle B": E.tableau_de_bord(e_B["valeur"], reel),
                        "Moyenne A et B": E.tableau_de_bord((e_A["valeur"] + e_B["valeur"]) / 2, reel)},
        "fourchette_A": E.fourchette(e_A["p10"], e_A["p90"], e_A["valeur"], reel),
        "fiabilite_A": E.par_groupe(e_A["valeur"], reel, e_A["fiabilite"]).to_dict("index"),
        "alpha": alpha,
        "A_bis": {"part_signalee (%)": round(float(e_A["vers_A_bis"].mean() * 100), 1),
                  "MAPE gardées (%)": round(float(((e_A["valeur"] - reel).abs() / reel)[~e_A["vers_A_bis"]].mean() * 100), 1),
                  "MAPE signalées (%)": round(float(((e_A["valeur"] - reel).abs() / reel)[e_A["vers_A_bis"]].mean() * 100), 1)},
        "A_meilleur_que_actuel (%)": round(float(((e_A["valeur"] - reel).abs() < (e_act["valeur"] - reel).abs()).mean() * 100), 1),
        "correlation_erreurs_A_B": round(float(np.corrcoef((e_A["valeur"] - reel) / reel, (e_B["valeur"] - reel) / reel)[0, 1]), 2),
        "modele_B": {"taux_ville": round(B.params["ville"], 4), "coef_biais": round(B.coef, 4),
                     "coef_pieces": {k: round(v, 3) for k, v in B.params["coef_pieces"].items()}},
    }
    if EXEMPLE in test.index:
        rapport["exemple_studio"] = {"prix_reel": float(reel[EXEMPLE]),
                                     "actuel": round(float(e_act.loc[EXEMPLE, "valeur"])),
                                     "A": round(float(e_A.loc[EXEMPLE, "valeur"])),
                                     "A_fourchette": [round(float(e_A.loc[EXEMPLE, "p10"])), round(float(e_A.loc[EXEMPLE, "p90"]))],
                                     "A_fiabilite": e_A.loc[EXEMPLE, "fiabilite"],
                                     "B": round(float(e_B.loc[EXEMPLE, "valeur"]))}
    return {"actuel": actuel, "A": A, "B": B}, rapport, e_A


def produire(base, alpha):
    """Apprend sur toutes les ventes : les modèles que la plateforme utilise."""
    journal(f"Production : {len(base)} ventes apprises ({base['date'].min().date()} -> {base['date'].max().date()})")
    actuel = ModeleActuel().entrainer(base)
    A = ModeleA().entrainer(base)
    A.alpha = alpha
    B = ModeleB().entrainer(base)
    rapport = {"periode_apprentissage": A.periode, "n_ventes": len(base), "alpha": alpha,
               "modele_B": {"taux_ville": round(B.params["ville"], 4), "coef_biais": round(B.coef, 4),
                            "annee_biais": B.annee_biais,
                            "coef_pieces": {k: round(v, 3) for k, v in B.params["coef_pieces"].items()}},
               "importance_A (€/m²)": A.importance(base).round(0).to_dict()}
    return {"actuel": actuel, "A": A, "B": B}, rapport


def sauver(modeles, rapport, nom):
    dossier = C.ARTEFACTS / nom
    for m in modeles.values():
        m.sauver(dossier)
    rapport["date_entrainement"] = time.strftime("%Y-%m-%d %H:%M")
    (dossier / "rapport.json").write_text(json.dumps(rapport, ensure_ascii=False, indent=2, default=str))
    journal(f"Sauvegardé dans {dossier}")


def afficher(rapport):
    print()
    print(pd.DataFrame(rapport["indicateurs"]).to_string())
    print("\nFourchette du modèle A :", rapport["fourchette_A"], "| alpha =", rapport["alpha"])
    print("Fiabilité :", pd.DataFrame(rapport["fiabilite_A"]).T.to_string(), sep="\n")
    print("A bis :", rapport["A_bis"])
    if "exemple_studio" in rapport:
        print("Studio de l'exemple :", rapport["exemple_studio"])
    print()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--evaluation", action="store_true", help="évaluation seule, sans les modèles de production")
    p.add_argument("--recalculer", action="store_true", help="reconstruit la table des ventes depuis les sources")
    args = p.parse_args()

    journal("Préparation des données")
    base = construire_base(force=args.recalculer)
    modeles, rapport, e_A = evaluer(base)
    sauver(modeles, rapport, f"evaluation_{C.ANNEE_TEST}")
    afficher(rapport)
    if not args.evaluation:
        alpha_prod = round(float(np.quantile(e_A["largeur"], C.CENTILE_ALPHA)), 2)   # largeurs de la dernière année
        modeles, rapport_prod = produire(base, alpha_prod)
        sauver(modeles, rapport_prod, "production")


if __name__ == "__main__":
    main()
