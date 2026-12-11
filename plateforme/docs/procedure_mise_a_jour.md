# Procédure de mise à jour

| Quand | Quoi | Commande |
|---|---|---|
| Avril et octobre (publication DVF) | Ajouter le nouveau millésime dans `config.ANNEES_DVF`, puis réentraîner | `python entraineur.py --recalculer` |
| Une fois par an (grille OLL) | Déposer `data/loyers/oll_AAAA.csv`, changer `config.ANNEE_OLL`, réentraîner | `python entraineur.py --recalculer` |
| Millésime BDNB | Supprimer `data/bdnb/*.csv` et `cache/bdnb_*`, changer l'URL dans `MdD_bdnb.py` | `python entraineur.py --recalculer` |
| Après chaque entraînement | Vérifier les indicateurs et lancer les tests | `python -m pytest tests` |

Ce que fait l'entraîneur à chaque fois :

1. Il reconstruit la table des ventes (preprocessing) et la met en cache.
2. Il mesure les modèles sur la dernière année (appris avant, testés après) : `artefacts/evaluation_2025/rapport.json`.
3. Il recalcule le seuil alpha (80e centile des largeurs de la dernière année) et la correction du biais du modèle B.
4. Il réapprend les trois modèles sur toutes les ventes : `artefacts/production/`, que la plateforme charge au démarrage.

Une erreur moyenne qui remonte de plus d'un point d'un entraînement à l'autre doit être examinée avant la mise en service.
