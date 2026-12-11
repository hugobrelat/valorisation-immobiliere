"""Interface commune aux modèles de valorisation (MdV).

Chaque modèle sait s'entraîner sur une table de ventes, estimer une table de biens
et se sauvegarder. L'entraîneur et l'estimateur ne connaissent que cette interface.
"""
from pathlib import Path

import joblib


class ModeleValorisation:
    nom = "modèle"
    fichier = "MdV"

    def entrainer(self, ventes):
        """Apprend sur une table de ventes au format de jointure.construire_base(). Renvoie self."""
        raise NotImplementedError

    def estimer(self, biens):
        """Renvoie un DataFrame indexé comme `biens`, avec au moins une colonne "valeur" (€)."""
        raise NotImplementedError

    def sauver(self, dossier):
        dossier = Path(dossier)
        dossier.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, dossier / f"{self.fichier}.joblib")

    @classmethod
    def charger(cls, dossier):
        return joblib.load(Path(dossier) / f"{cls.fichier}.joblib")
