"""Paramètres communs à tout le projet.

Tout chiffre qui pilote un calcul est ici, avec sa raison. Les autres fichiers
importent ce module plutôt que de recopier une valeur.
"""
import os
from pathlib import Path

# ---------------------------------------------------------------- chemins
RACINE = Path(__file__).resolve().parent            # racine du dépôt
# Données : la variable d'environnement VALO_DATA si elle existe ; sinon le dossier data de
# l'étude de cas (Cas concret/data) s'il est là ; sinon le dossier data/ du dépôt cloné.
_DATA_ETUDE = RACINE.parent.parent / "data"
DATA = Path(os.environ.get("VALO_DATA")
            or (_DATA_ETUDE if (_DATA_ETUDE / "etape4b_apparts_bdnb.csv").exists() else RACINE / "data"))
CACHE = RACINE / "cache"                            # tables préparées, recalculables à tout moment
ARTEFACTS = RACINE / "artefacts"                    # modèles entraînés (écrits par entraineur.py)

# ---------------------------------------------------------------- périmètre
INSEE = "63113"                                     # Clermont-Ferrand
DEP = INSEE[:2]
ANNEES_DVF = range(2021, 2026)                      # millésimes DVF géolocalisés disponibles
ORIGINE_MOIS = "2021-01-01"                         # la date devient "mois écoulés depuis"

# ---------------------------------------------------------------- nettoyage DVF (étape 0)
NATURES = ["Vente", "Vente en l'état futur d'achèvement"]
VALEUR_MIN = 1_000                                  # €, en dessous : cession symbolique
SURFACE_MIN = 9                                     # m², surface minimale d'un logement décent
PRIX_M2_MIN, PRIX_M2_MAX = 200, 30_000              # €/m², bornes des erreurs de saisie

# ---------------------------------------------------------------- modèle actuel (étape 1)
DEMI_VIE = 3.0                                      # ans : une vente de 3 ans pèse moitié moins
ASSEZ_COMPARABLES = 3
RAYON_RUE, RAYON_QUARTIER = 150, 700                # mètres

# ---------------------------------------------------------------- modèle A (étapes 2 à 5 et 11)
RAYON_DPE = 25                                      # m : les DPE "de l'immeuble"
REGLAGES_A = dict(learning_rate=0.03, max_iter=500, max_leaf_nodes=31)   # validation croisée temporelle
VARIABLES_DVF = ["surface", "pieces", "lat", "lon", "mois", "neuf", "n_dep", "n_appart"]
VARIABLES_DPE = ["dpe_n", "dpe_eti", "dpe_passoire", "dpe_annee"]
VARIABLES_REVENU = ["revenu"]
VARIABLES_BDNB = ["bdnb_niveaux", "bdnb_annee", "bdnb_nb_log", "bdnb_mur", "bdnb_hauteur",
                  "bdnb_altitude", "bdnb_emprise", "bdnb_lots", "bdnb_parkings", "bdnb_dist_mh",
                  "bdnb_perim_mh", "bdnb_qpv", "bdnb_social"]
VARIABLES_LOGEMENT = ["logement_fg"]               # 1 si le logement lui-même est classé F ou G
VARIABLES_A = (VARIABLES_DVF + VARIABLES_DPE + VARIABLES_REVENU
               + VARIABLES_BDNB + VARIABLES_LOGEMENT)          # 27 variables
CATEGORIELLES_A = ["bdnb_mur"]
QUANTILES = {"p10": 0.10, "q25": 0.25, "p90": 0.90}  # fourchette à 80 % et valeur prudente
SEUILS_FIABILITE = (0.45, 0.55)                     # largeur (P90 - P10) / P50 : tiers des largeurs 2024
CENTILE_ALPHA = 0.80                                # alpha = 80e centile des largeurs de l'année précédente
SURFACE_A_BIS = 100                                 # m² : au-delà, le bien part en revue (A bis)
PLAFOND_A_BIS = 0.30                                # ajustement qualitatif total limité à +/- 30 %

# ---------------------------------------------------------------- modèle B (étape 6)
OBSERVATOIRE_OLL = "B6300"                          # agglomération de Clermont
ANNEE_OLL = 2024
MIN_VENTES_QUARTIER = 15                            # sous ce seuil, on prend le taux de la ville
TRAVAUX_M2 = 400                                    # €/m² pour sortir un logement de F-G
MOIS_PERDUS = 3                                     # mois sans loyer pendant les travaux

# ---------------------------------------------------------------- modules de conseil
CALENDRIER_CLIMAT = {"G": 2025, "F": 2028, "E": 2034}   # interdiction de louer (loi Climat et résilience)
TAUX_SANS_RISQUE = 0.025
CHARGES_PORTAGE = 0.015                             # en % de la valeur, par an
NEGOCIATION = 0.03

# ---------------------------------------------------------------- évaluation
ANNEE_TEST = 2025                                   # les ventes 2025 ne servent qu'à mesurer
GRAINE = 0                                          # random_state : résultats reproductibles
