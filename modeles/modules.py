"""Modules de conseil, appliqués à la valeur du modèle A ou du modèle B (section 5 de l'étude).

- Stress test DPE (opérationnel) : que vaut le bien s'il est classé F ou G et doit
  être mis aux normes avant d'être loué ?
- Valeur de réalisation (concept) : que toucherait le client s'il devait vendre vite ?
"""
from datetime import date

import config as C


def stress_test_dpe(valeur_renove, surface, loyer_an, classe=None, annee=None):
    """Valeur après mise aux normes = valeur du bien rénové - travaux - loyers perdus."""
    annee = annee or date.today().year
    travaux = C.TRAVAUX_M2 * surface
    loyers_perdus = loyer_an / 12 * C.MOIS_PERDUS
    valeur = valeur_renove - travaux - loyers_perdus
    classe = (classe or "").upper() or None
    if classe in C.CALENDRIER_CLIMAT:
        interdit = C.CALENDRIER_CLIMAT[classe]
        statut = (f"Location interdite depuis {interdit}" if interdit <= annee
                  else f"Location interdite à partir de {interdit}")
    elif classe:
        statut = "Pas d'interdiction prévue pour cette classe : test fait comme si le logement était classé G"
    else:
        statut = "Classe du logement inconnue : test fait comme s'il était classé G"
    return {"travaux": travaux, "loyers_perdus": loyers_perdus, "valeur_apres_normes": valeur,
            "decote": valeur / valeur_renove - 1, "statut": statut, "concerne": classe in (None, "F", "G")}


def valeur_realisation(valeur, delai_mois=12, taux_sans_risque=C.TAUX_SANS_RISQUE,
                       charges=C.CHARGES_PORTAGE, negociation=C.NEGOCIATION):
    """Décote = (taux sans risque + charges) x délai + négociation. Sert au conseil, pas à l'IFI."""
    decote = (taux_sans_risque + charges) * delai_mois / 12 + negociation
    return {"decote": decote, "valeur": valeur * (1 - decote), "delai_mois": delai_mois}
