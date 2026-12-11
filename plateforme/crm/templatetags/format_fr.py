"""Formats français pour les gabarits : 63 639 €, 6,03 %, 13,9, 24 novembre 2025."""
from django import template

register = template.Library()
ESP = "\u00a0"   # espace insécable (l'espace fine disparaît en gras dans certaines polices)


def _nombre(x, dec=0):
    if x is None or x == "":
        return "—"
    s = f"{float(x):,.{dec}f}"
    return s.replace(",", ESP).replace(".", ",")


@register.filter
def euros(x):
    return "—" if x is None else f"{_nombre(x)}{ESP}€"


@register.filter
def pct(x, dec=1):
    return "—" if x is None else f"{_nombre(float(x) * 100, int(dec))}{ESP}%"


@register.filter
def nombre(x, dec=0):
    return _nombre(x, int(dec))


@register.filter
def annee(x):
    """Une année s'écrit sans séparateur de milliers : 2017, pas 2 017."""
    try:
        return str(int(round(float(x))))
    except (TypeError, ValueError):
        return "—"


@register.filter
def signe_pct(x, dec=1):
    if x is None:
        return "—"
    return ("+" if float(x) > 0 else "") + pct(x, dec)


MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]


@register.filter
def date_fr(x):
    """'2025-11-24' -> '24 novembre 2025'."""
    try:
        a, m, j = (int(t) for t in str(x)[:10].split("-"))
    except ValueError:
        return x or "—"
    return f"{j}{ESP}{MOIS[m - 1]}{ESP}{a}"


@register.filter
def epoque(x):
    """Colonne de la grille OLL -> texte : "1. Avant 1946" -> "immeuble d'avant 1946"."""
    x = str(x or "")
    if not x or x == "Ensemble":
        return "toutes époques (année de l'immeuble inconnue)"
    texte = x.split(". ", 1)[-1].lower()
    if texte.startswith("entre"):
        texte = texte.replace("-", " et ")
    return ("immeuble d'" if texte.startswith("a") else "immeuble construit ") + texte
