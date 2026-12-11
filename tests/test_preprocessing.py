"""Le preprocessing redonne exactement les tables des notebooks (étapes 0 à 4)."""
import numpy as np
import pandas as pd
import pytest

import config as C
from preprocessing.jointure import construire_base
from preprocessing.MdD_loyers import cle_epoque, cle_pieces

# Les chiffres de l'étude supposent ses données (dossier data de l'étude de cas, non publié)
etude = pytest.mark.skipif(not (C.DATA / "etape4b_apparts_bdnb.csv").exists(),
                           reason="données de l'étude de cas absentes : voir le README")


@etude
def test_population():
    a = construire_base()
    assert len(a) == 9698
    assert (a["date"].dt.year == 2025).sum() == 1838
    assert round(a.loc["2024-760029", "prix_m2"]) == 1821        # 1 appartement + 1 cave, 96 500 €


@etude
def test_variables_identiques_aux_notebooks():
    a = construire_base()
    ref = pd.read_csv(C.DATA / "etape4b_apparts_bdnb.csv", index_col="id_mutation").loc[a.index]
    for v in C.VARIABLES_DVF + C.VARIABLES_DPE + C.VARIABLES_REVENU + C.VARIABLES_BDNB:
        if v in ("mois", "neuf"):
            continue
        assert np.allclose(a[v].astype(float), ref[v].astype(float), equal_nan=True), v


def test_cles_grille_oll():
    assert cle_pieces(1) == "Appart 1P" and cle_pieces(6) == "Appart 4P+"
    assert cle_epoque(float("nan")) == "Ensemble" and cle_epoque(1960) == "2. Entre 1946-1970"
