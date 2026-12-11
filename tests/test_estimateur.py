"""Les chiffres de l'étude de cas, retrouvés par l'entraîneur et l'estimateur.

Prérequis : les données de l'étude de cas et python entraineur.py (artefacts evaluation_2025).
Sans elles (dépôt cloné), ces tests sont sautés : voir le README.
"""
import json

import pytest

import config as C
from estimateur import Estimateur
from modeles import modules

FICHIER_RAPPORT = C.ARTEFACTS / "evaluation_2025" / "rapport.json"
RAPPORT = json.loads(FICHIER_RAPPORT.read_text()) if FICHIER_RAPPORT.exists() else None
etude = pytest.mark.skipif(RAPPORT is None or not (C.DATA / "etape4b_apparts_bdnb.csv").exists(),
                           reason="données de l'étude de cas ou artefacts absents : voir le README")


@pytest.fixture(scope="module")
def studio():
    return Estimateur("evaluation_2025").estimer_vente("2025-804984")


@etude
def test_indicateurs_2025():
    ind = RAPPORT["indicateurs"]
    assert ind["Modèle actuel"]["MAPE (%)"] == 25.3
    assert ind["Modèle actuel"]["MAE (€)"] == 29314
    assert ind["Modèle A"]["MAPE (%)"] == 19.6
    assert ind["Modèle A"]["± 20 % (%)"] == 67.4
    assert ind["Modèle B"]["MAPE (%)"] == 23.6
    assert ind["Modèle B"]["Biais médian (%)"] == -0.5


@etude
def test_fourchette_et_fiabilite():
    assert abs(RAPPORT["fourchette_A"]["Couverture (%)"] - 77.8) <= 0.2
    f = RAPPORT["fiabilite_A"]
    assert f["Élevée"]["MAPE (%)"] < f["Moyenne"]["MAPE (%)"] < f["Faible"]["MAPE (%)"]


@etude
def test_studio_modele_B(studio):
    B = studio["B"]
    assert round(B["loyer_an"]) == 3836                       # 13,9 €/m² x 23 m² x 12
    assert round(B["taux"], 4) == 0.0603                      # 5,13 % x 1,150 x 1,0229
    assert abs(B["valeur"] - 63639) < 1


@etude
def test_studio_stress_test(studio):
    assert abs(studio["modules"]["stress_test_dpe"]["valeur_apres_normes"] - 53480) < 1


@etude
def test_studio_modele_A(studio):
    A = studio["A"]
    assert abs(A["valeur"] / 59532 - 1) < 0.02               # 59 532 € dans l'étude (version à 26 variables)
    assert A["p10"] <= A["valeur"] <= A["p90"]
    assert A["fiabilite"] == "Élevée" and not A["vers_A_bis"]
    e = A["explication"]
    somme = e["base"] + sum(c["euros"] for c in e["contributions"]) + e["autres"]
    assert abs(somme - e["total"]) < 1                        # les contributions SHAP s'additionnent


def test_valeur_realisation():
    r = modules.valeur_realisation(100_000)
    assert abs(r["decote"] - 0.07) < 1e-9                     # (2,5 % + 1,5 %) x 1 an + 3 %
