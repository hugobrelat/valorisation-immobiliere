"""MdD_filosofi : le revenu du quartier (INSEE Filosofi 2019, carreaux de 200 m).

Le fichier national pèse 465 Mo ; on n'en garde que les carreaux de la commune,
mis en cache au premier appel. Repris de l'étape 4.
"""
import subprocess
import zipfile

import numpy as np
import pandas as pd

import config as C

URL = "https://www.insee.fr/fr/statistiques/fichier/7655475/Filosofi2019_carreaux_200m_csv.zip"
CACHE = C.CACHE / f"filosofi_{C.INSEE}.csv"


def laea(lat, lon):
    """Projection LAEA Europe (EPSG:3035), celle des identifiants de carreaux INSEE."""
    a_, e2 = 6378137.0, 0.00669438002290
    e = np.sqrt(e2)
    lat0, lon0 = np.radians(52), np.radians(10)
    q = lambda p: (1 - e2) * (np.sin(p) / (1 - e2 * np.sin(p) ** 2)
                              - np.log((1 - e * np.sin(p)) / (1 + e * np.sin(p))) / (2 * e))
    qp = q(np.pi / 2)
    beta = lambda p: np.arcsin(q(p) / qp)
    phi, lam = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float))
    b0, b = beta(lat0), beta(phi)
    Rq = a_ * np.sqrt(qp / 2)
    D = a_ * (np.cos(lat0) / np.sqrt(1 - e2 * np.sin(lat0) ** 2)) / (Rq * np.cos(b0))
    B = Rq * np.sqrt(2 / (1 + np.sin(b0) * np.sin(b) + np.cos(b0) * np.cos(b) * np.cos(lam - lon0)))
    x = 4321000 + B * D * np.cos(b) * np.sin(lam - lon0)
    y = 3210000 + (B / D) * (np.cos(b0) * np.sin(b) - np.sin(b0) * np.cos(b) * np.cos(lam - lon0))
    return x, y


def carreau(lat, lon):
    x, y = laea(np.atleast_1d(lat), np.atleast_1d(lon))
    return ["CRS3035RES200mN" + str(int(yy // 200 * 200)) + "E" + str(int(xx // 200 * 200))
            for xx, yy in zip(x, y)]


def charger_revenus():
    """Niveau de vie moyen par habitant de chaque carreau de la commune."""
    if CACHE.exists():
        return pd.read_csv(CACHE, index_col="idcar_200m")["revenu"]
    dossier = C.DATA / "insee"
    national = dossier / "carreaux_200m_met.csv"
    if not national.exists():                              # téléchargement unique (62 Mo zippés)
        import requests
        dossier.mkdir(parents=True, exist_ok=True)
        z = dossier / "filo200.zip"
        z.write_bytes(requests.get(URL, timeout=600).content)
        zipfile.ZipFile(z).extractall(dossier)
        subprocess.run(["tar", "-xf", "Filosofi2019_carreaux_200m_csv.7z"], cwd=dossier, check=True)
    filo = pd.read_csv(national, usecols=["idcar_200m", "lcog_geo", "ind", "ind_snv"], dtype={"lcog_geo": str})
    filo = filo[filo["lcog_geo"].str.contains(C.INSEE)].copy()
    filo["revenu"] = filo["ind_snv"] / filo["ind"]
    C.CACHE.mkdir(exist_ok=True)
    filo[["idcar_200m", "revenu"]].to_csv(CACHE, index=False)
    return filo.set_index("idcar_200m")["revenu"]


def revenu(lat, lon, revenus=None):
    revenus = charger_revenus() if revenus is None else revenus
    return pd.Series(carreau(lat, lon)).map(revenus).values
