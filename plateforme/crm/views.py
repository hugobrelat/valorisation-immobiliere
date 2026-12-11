"""Pages des outils de valorisation : saisie à gauche, restitutions à droite.

La logique de calcul n'est pas ici : chaque page appelle estimateur.Estimateur,
le même point d'entrée que la ligne de commande et les tests.

- Un bien saisi est estimé avec les modèles de production (appris sur toutes les ventes).
- Une vente tirée au hasard est estimée avec les modèles d'évaluation (appris sur
  2021-2024) : elle date de 2025, ils ne l'ont jamais vue, et on peut comparer
  l'estimation à son vrai prix.
"""
import json

from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from estimateur import Estimateur

OUTILS = {
    "MdV_A": {"nom": "Modèle A", "titre": "Valeur par les caractéristiques",
              "accroche": "Valeur de marché, fourchette, fiabilité et ce qui fait le prix."},
    "MdV_B": {"nom": "Modèle B", "titre": "Valeur par le revenu",
              "accroche": "Loyer de marché ÷ taux du quartier, stress test DPE et valeur de réalisation."},
}
_ESTIMATEURS = {}


def estimateur(version="production"):
    if version not in _ESTIMATEURS:
        _ESTIMATEURS[version] = Estimateur(version)
    return _ESTIMATEURS[version]


def _lire_formulaire(data):
    v, err = {}, []
    v["adresse"] = (data.get("adresse") or "").strip()
    if not v["adresse"]:
        err.append("Indiquer l'adresse du bien.")
    for champ, mini, maxi, nom in (("surface", 9, 400, "La surface"), ("pieces", 1, 12, "Le nombre de pièces")):
        try:
            v[champ] = float(str(data.get(champ, "")).replace(",", "."))
            if not mini <= v[champ] <= maxi:
                err.append(f"{nom} doit être comprise entre {mini} et {maxi}.")
        except ValueError:
            err.append(f"{nom} est manquant ou invalide.")
    v["classe_dpe"] = (data.get("classe_dpe") or "").upper() or None
    v["neuf"] = data.get("neuf") in ("on", "true", True, "1")
    try:
        v["n_dep"] = int(data.get("n_dep") or 0)
    except ValueError:
        v["n_dep"] = 0
    return v, err


def _saisie_vente(r):
    b = r["bien"]
    return {"adresse": r["vente"]["adresse"], "surface": f"{b['surface']:g}", "pieces": f"{b['pieces']:g}",
            "classe_dpe": "", "n_dep": str(b["n_dep"]), "neuf": b["neuf"]}


def accueil(request):
    return render(request, "accueil.html", {"outils": OUTILS})


def outil(request, code):
    if code not in OUTILS:
        raise Http404("Outil inconnu")
    if request.GET.get("hasard"):                          # nouvelle vente, adresse de page partageable
        return redirect(f"{request.path}?vente={estimateur('evaluation_2025').tirer_vente()}")

    saisie, resultat, erreurs = {}, None, []
    if request.method == "POST":
        saisie = request.POST.dict()
        valeurs, erreurs = _lire_formulaire(request.POST)
        if not erreurs:
            try:
                resultat = estimateur().estimer(**valeurs)
            except ValueError as e:                        # adresse introuvable, hors de Clermont...
                erreurs.append(str(e))
            except Exception as e:                         # API indisponible, etc.
                erreurs.append(f"Estimation impossible : {e}")
    elif request.GET.get("vente"):
        try:
            resultat = estimateur("evaluation_2025").estimer_vente(request.GET["vente"])
            saisie = _saisie_vente(resultat)
        except (KeyError, ValueError):
            erreurs.append("Vente introuvable : en tirer une autre.")
    return render(request, f"{code}.html", {"code": code, "outil": OUTILS[code], "saisie": saisie,
                                            "erreurs": erreurs, "resultat": resultat, "classes": "ABCDEFG"})


@require_POST
def api_estimer(request):
    data = json.loads(request.body or "{}")
    valeurs, erreurs = _lire_formulaire(data)
    if erreurs:
        return JsonResponse({"erreurs": erreurs}, status=400)
    try:
        return JsonResponse(estimateur().estimer(**valeurs))
    except ValueError as e:
        return JsonResponse({"erreurs": [str(e)]}, status=400)
