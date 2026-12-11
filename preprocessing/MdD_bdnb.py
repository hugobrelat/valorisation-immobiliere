"""MdD_bdnb : le bâtiment de chaque bien (BDNB du CSTB, extrait Puy-de-Dôme).

La clé commune avec DVF est la parcelle cadastrale : parcelle -> bâtiments posés
dessus -> on garde l'immeuble collectif qui a le plus de logements. On en tire
13 variables (étages, année, matériau des murs, copropriété, monument historique...).
Repris de l'étape 4, cellule 4.
"""
import json
import zipfile

import pandas as pd

import config as C

URL = ("https://open-data.s3.fr-par.scw.cloud/bdnb_millesime_2026-02-b/millesime_2026-02-b_dep63/"
       "open_data_millesime_2026-02-b_dep63_csv.zip")
TABLES = ["rel_batiment_groupe_parcelle", "batiment_groupe", "batiment_groupe_ffo_bat",
          "batiment_groupe_bdtopo_bat", "batiment_groupe_rnc", "batiment_groupe_qpv",
          "batiment_groupe_merimee", "batiment_groupe_urbanisme", "batiment_groupe_rpls"]
DOSSIER = C.DATA / "bdnb"
CACHE_BAT = C.CACHE / "bdnb_batiments.pkl"
CACHE_MURS = C.CACHE / "bdnb_murs.json"


def _extraire():
    """Télécharge l'extrait départemental (502 Mo) et n'en garde que les tables utiles."""
    if all((DOSSIER / f"{t}.csv").exists() for t in TABLES):
        return
    import requests
    DOSSIER.mkdir(parents=True, exist_ok=True)
    z = DOSSIER / URL.rsplit("/", 1)[1]
    if not z.exists():
        z.write_bytes(requests.get(URL, timeout=1200).content)
    with zipfile.ZipFile(z) as f:
        for t in TABLES:
            (DOSSIER / f"{t}.csv").write_bytes(f.read(f"csv/{t}.csv"))


def _lire(table, colonnes):
    return pd.read_csv(DOSSIER / f"{table}.csv", sep=";", usecols=["batiment_groupe_id"] + colonnes,
                       low_memory=False)


def charger_batiments():
    """Une ligne par bâtiment, avec les colonnes des six tables thématiques (mise en cache)."""
    if CACHE_BAT.exists():
        return pd.read_pickle(CACHE_BAT)
    _extraire()
    bat = _lire("batiment_groupe", ["s_geom_groupe"])
    for t, cols in [("batiment_groupe_ffo_bat", ["nb_niveau", "annee_construction", "usage_niveau_1_txt",
                                                  "mat_mur_txt", "nb_log"]),
                    ("batiment_groupe_bdtopo_bat", ["hauteur_mean", "altitude_sol_mean"]),
                    ("batiment_groupe_rnc", ["nb_lot_tot", "nb_lot_garpark"]),
                    ("batiment_groupe_qpv", ["qpv_code_qp"]),
                    ("batiment_groupe_merimee", ["distance_batiment_historique_plus_proche"]),
                    ("batiment_groupe_urbanisme", ["contrainte_urbanisme_ac1"])]:
        bat = bat.merge(_lire(t, cols).drop_duplicates("batiment_groupe_id"), on="batiment_groupe_id", how="left")
    social = _lire("batiment_groupe_rpls", ["nb_log"]).rename(columns={"nb_log": "nb_log_social"})
    bat = bat.merge(social.drop_duplicates("batiment_groupe_id"), on="batiment_groupe_id", how="left")
    C.CACHE.mkdir(exist_ok=True)
    bat.to_pickle(CACHE_BAT)
    return bat


def charger_liens():
    _extraire()
    return pd.read_csv(DOSSIER / "rel_batiment_groupe_parcelle.csv", sep=";",
                       usecols=["batiment_groupe_id", "parcelle_id"])


class Bdnb:
    """Les tables BDNB chargées une fois, interrogées par parcelle."""

    def __init__(self):
        self.bat = charger_batiments()
        self.liens = charger_liens()
        self.murs = json.loads(CACHE_MURS.read_text()) if CACHE_MURS.exists() else None

    def decrire(self, parcelles, index=None):
        """parcelles : liste de chaînes "p1;p2" (une par bien). Renvoie les 13 variables bdnb_*."""
        index = range(len(parcelles)) if index is None else index
        v = pd.DataFrame({"cle": list(index), "parcelle_id": list(parcelles)})
        v["parcelle_id"] = v["parcelle_id"].fillna("").str.split(";")
        v = v.explode("parcelle_id")
        lien = v.merge(self.liens, on="parcelle_id").merge(self.bat, on="batiment_groupe_id", how="left")
        # Plusieurs bâtiments sur la parcelle : l'immeuble d'habitation collectif qui a le plus de logements
        lien["priorite"] = ((lien["usage_niveau_1_txt"] == "Résidentiel collectif") * 1e6
                            + lien["nb_log"].fillna(0) * 10 + lien["s_geom_groupe"].fillna(0) / 1e5)
        b = (lien.sort_values("priorite", ascending=False).drop_duplicates("cle")
             .set_index("cle").reindex(list(index)))

        if self.murs is None:            # les 8 matériaux les plus fréquents, fixés une fois pour toutes
            self.murs = sorted(b["mat_mur_txt"].value_counts().index[:8].tolist() + ["AUTRE"])
            C.CACHE.mkdir(exist_ok=True)
            CACHE_MURS.write_text(json.dumps(self.murs, ensure_ascii=False))
        mur = b["mat_mur_txt"].where(b["mat_mur_txt"].isin(self.murs), "AUTRE")
        code_mur = mur.map({m: i for i, m in enumerate(self.murs)}).where(b["mat_mur_txt"].notna())

        out = pd.DataFrame(index=b.index)
        out["bdnb_niveaux"] = b["nb_niveau"]
        out["bdnb_annee"] = b["annee_construction"]
        out["bdnb_nb_log"] = b["nb_log"]
        out["bdnb_mur"] = code_mur
        out["bdnb_hauteur"] = b["hauteur_mean"]
        out["bdnb_altitude"] = b["altitude_sol_mean"]
        out["bdnb_emprise"] = b["s_geom_groupe"]
        out["bdnb_lots"] = b["nb_lot_tot"]
        out["bdnb_parkings"] = b["nb_lot_garpark"]
        out["bdnb_dist_mh"] = b["distance_batiment_historique_plus_proche"].fillna(500)
        out["bdnb_perim_mh"] = b["contrainte_urbanisme_ac1"].fillna(0).astype(float)
        out["bdnb_qpv"] = b["qpv_code_qp"].notna().astype(int)
        out["bdnb_social"] = (b["nb_log_social"] / b["nb_log"]).clip(0, 1).fillna(0)
        out["bdnb_trouve"] = b["batiment_groupe_id"].notna()
        return out
