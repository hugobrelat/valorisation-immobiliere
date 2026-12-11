"""MdD_adresse : de l'adresse saisie à la position, à la parcelle et au quartier.

- Base Adresse Nationale (BAN) : adresse -> coordonnées, nom de la voie.
- API Carto de l'IGN (cadastre) : coordonnées -> parcelle -> section cadastrale.
Les deux API sont publiques, gratuites et sans clé. Si l'API cadastre ne répond
pas, on prend la parcelle de la vente DVF la plus proche (à moins de 60 m).
"""
import json
import urllib.parse
import urllib.request

import numpy as np

import config as C

URL_BAN = "https://api-adresse.data.gouv.fr/search/?"
URL_CADASTRE = "https://apicarto.ign.fr/api/cadastre/parcelle?"


def _get_json(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "valorisation-immobiliere/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def geocoder(adresse):
    """Adresse -> dict(lat, lon, label, voie, score, insee). Lève ValueError si introuvable."""
    q = urllib.parse.urlencode({"q": adresse, "citycode": C.INSEE, "limit": 1})
    res = _get_json(URL_BAN + q).get("features", [])
    if not res:
        raise ValueError(f"Adresse introuvable dans la BAN : {adresse!r}")
    p, (lon, lat) = res[0]["properties"], res[0]["geometry"]["coordinates"]
    if p.get("score", 0) < 0.5:
        raise ValueError(f"Adresse trop incertaine (score {p.get('score', 0):.2f}) : {p.get('label')}")
    return {"lat": lat, "lon": lon, "label": p.get("label"), "voie": p.get("street") or p.get("name"),
            "score": round(p.get("score", 0), 2), "insee": p.get("citycode"), "type": p.get("type")}


def _distance_bord(lat, lon, geometrie):
    k = np.cos(np.radians(lat))
    polys = geometrie["coordinates"] if geometrie["type"] == "MultiPolygon" else [geometrie["coordinates"]]
    meilleur = np.inf
    for poly in polys:
        for anneau in poly:
            p = np.array([((x - lon) * k * 111320, (y - lat) * 110540) for x, y in anneau])
            a, b = p[:-1], p[1:]
            ab = b - a
            t = np.clip(-(a * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
            meilleur = min(meilleur, float(np.hypot(*(a + t[:, None] * ab).T).min()))
    return meilleur


def parcelle_api(lat, lon):
    """Parcelle la plus proche : carré de 30 m, puis de 100 m (places, grands carrefours)."""
    for demi_cote in (0.00015, 0.0006):
        p = _parcelle_carre(lat, lon, demi_cote)
        if p:
            return p
    return None


def _parcelle_carre(lat, lon, demi_cote):
    """Identifiant (14 caractères) de la parcelle la plus proche du point, dans un carré.

    Le point BAN tombe souvent sur la façade ou la voirie, hors de toute parcelle :
    on interroge donc un carré autour du point et on garde la parcelle la plus proche.
    """
    d = demi_cote
    carre = {"type": "Polygon", "coordinates": [[[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d],
                                                  [lon - d, lat + d], [lon - d, lat - d]]]}
    res = _get_json(URL_CADASTRE + urllib.parse.urlencode({"geom": json.dumps(carre)}))
    feats = [f for f in res.get("features", []) if f.get("geometry")]
    if not feats:
        return None
    f = min(feats, key=lambda f: _distance_bord(lat, lon, f["geometry"]))
    p = f["properties"]
    return p.get("idu") or (p["code_insee"] + p["com_abs"] + p["section"].zfill(2) + p["numero"].zfill(4))


def parcelle_proche(lat, lon, ventes, rayon=60):
    k = np.cos(np.radians(lat))
    d = np.hypot((ventes["lon"].values - lon) * k * 111320, (ventes["lat"].values - lat) * 110540)
    i = int(np.argmin(d))
    return ventes["parcelles"].iloc[i].split(";")[0] if d[i] <= rayon else None


def localiser(adresse, ventes=None):
    """Adresse -> position, voie, parcelle et section, avec la source utilisée pour la parcelle."""
    g = geocoder(adresse)
    if g["insee"] != C.INSEE:
        raise ValueError("Le modèle n'est calibré que sur Clermont-Ferrand.")
    parcelle, source = None, "API Carto (cadastre)"
    try:
        parcelle = parcelle_api(g["lat"], g["lon"])
    except Exception:
        parcelle = None
    if parcelle is None and ventes is not None:
        parcelle, source = parcelle_proche(g["lat"], g["lon"], ventes), "vente DVF la plus proche"
    g.update(parcelle=parcelle, source_parcelle=source if parcelle else "aucune",
             section=parcelle[8:10] if parcelle else None)
    return g
