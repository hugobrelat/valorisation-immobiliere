# valorisation-immobiliere

Code de mon étude de cas : estimer la valeur d'un appartement à Clermont-Ferrand, avec une fourchette de prix et une explication de l'estimation.

J'y ai mis les deux modèles que je propose (A et B), l'outil d'estimation de départ (le « modèle actuel ») que j'ai reproduit pour avoir un point de comparaison, et une petite maquette Django. Les noms de fichiers suivent une convention simple : MdD = modèle de données, MdV = modèle de valorisation.

## Les modèles

| Modèle | Principe | Ce qu'il donne |
|---|---|---|
| Modèle actuel | Médiane pondérée des prix au m² des ventes comparables, à la première échelle qui en compte au moins trois : même rue à moins de 150 m, puis quartier (700 m), puis commune. Une vente de trois ans pèse moitié moins qu'une vente récente. | La valeur de référence |
| Modèle A (caractéristiques) | Gradient boosting appris sur les ventes réelles avec 27 variables (surface, position, immeuble, DPE, revenu du quartier...). Il prédit un prix au m², multiplié ensuite par la surface. | Valeur, fourchette P10-P90, niveau de fiabilité, alerte "modèle A bis", explication du prix variable par variable (SHAP) |
| Modèle B (revenu) | Loyer OLL au m² x surface x 12 / (taux du quartier x coef. des pièces x correction du biais) - coût DPE attendu. Le taux du quartier est le rendement brut médian des ventes de la section cadastrale (celui de la ville s'il y a moins de 15 ventes). | Valeur, stress test DPE, sensibilité au taux |

## Résultats sur les ventes 2025

Les modèles sont appris sur 2021-2024 et testés sur les ventes 2025, qu'ils n'ont jamais vues.

| | Modèle actuel | Modèle A | Modèle B |
|---|---|---|---|
| Erreur moyenne | 25,3 % | 19,6 % | 23,6 % |
| Erreur moyenne en euros | 29 314 € | 22 840 € | 27 777 € |
| Ventes à +/- 20 % | 55,3 % | 67,4 % | 56,9 % |
| Biais médian | +0,8 % | +0,1 % | -0,5 % |

La fourchette P10-P90 du modèle A contient près de 78 % des prix réels de 2025 (objectif : 80 %).

Pour le studio pris en exemple dans l'étude (23 m², vendu 56 900 €) : 63 639 € avec le modèle B, 53 480 € après stress test DPE, et 59 263 € avec le modèle A (59 532 € dans l'étude, qui utilisait la version à 26 variables).

## Sources de données

| Source | Producteur | Accès | Mise à jour | Utilisée pour |
|---|---|---|---|---|
| DVF géolocalisées | DGFiP (data.gouv.fr) | CSV par commune, téléchargé par `MdD_dvf` | Avril et octobre | Les ventes (apprentissage et test), le taux du quartier de B |
| DPE | ADEME | API sans clé (`MdD_dpe`) | En continu | DPE de l'immeuble (A), part de passoires (B) |
| BDNB | CSTB | Extrait départemental de 502 Mo, téléchargé par `MdD_bdnb` | Plusieurs fois par an | 13 variables sur le bâtiment (A) |
| Filosofi 2019 | INSEE | Carreaux de 200 m, téléchargés par `MdD_filosofi` | Millésime figé | Revenu du quartier (A) |
| Loyers OLL | ANIL | Fichier annuel dans `data/loyers/` (`MdD_loyers`) | Une fois par an, à la main | Loyer au m² (B) |
| Base Adresse Nationale | data.gouv.fr | API, à chaque estimation (`MdD_adresse`) | - | Position du bien saisi |
| Cadastre | IGN (API Carto) | API, à chaque estimation (`MdD_adresse`) | - | Parcelle et section du bien (taux du quartier de B) |

## Installation

```bash
git clone https://github.com/hugobrelat/valorisation-immobiliere.git
cd valorisation-immobiliere
pip install -r requirements.txt
python entraineur.py          # données, évaluation 2025, modèles de production
python -m pytest tests
python estimateur.py --adresse "8 rue Blatin, Clermont-Ferrand" --surface 23 --pieces 1 --dpe D
python plateforme/manage.py runserver 8000     # puis http://localhost:8000
```

Le premier lancement de `entraineur.py` télécharge les sources (plusieurs centaines de Mo, surtout la BDNB), ça prend quelques minutes. Les tables préparées sont ensuite gardées dans `cache/` et l'entraînement prend environ 40 secondes.

## Ce qui n'est pas dans le dépôt

Le dossier `data/` n'est pas versionné, sauf la grille OLL : le code télécharge lui-même les autres sources. Je n'ai pas publié deux tables de l'étude qui reprennent les ventes DVF une par une :
- `etape4b_apparts_bdnb.csv`, la table des notebooks, qui sert à vérifier le preprocessing ;
- `etape11/04_dpe_logement_adresse.csv`, la classe DPE du logement vendu, retrouvée à partir de son adresse.

Du coup, dans un dépôt cloné :
- le modèle A apprend sans la classe DPE du logement vendu, comme la version à 26 variables de l'étude (19,8 % d'erreur en 2025) ;
- les 7 tests qui vérifient les chiffres exacts de l'étude sont sautés, les 2 autres tournent ;
- les chiffres peuvent un peu bouger, car DVF est republié deux fois par an.

Pour retrouver exactement les chiffres de l'étude, il faut indiquer le dossier de ses données : `export VALO_DATA=/chemin/vers/data`.

## Organisation du code

| Fichier ou dossier | Rôle |
|---|---|
| `config.py` | Tous les paramètres (chemins, filtres, réglages, seuils) |
| `preprocessing/MdD_*.py` | Un modèle de données par source : DVF, DPE, BDNB, Filosofi, loyers OLL, adresse (BAN et cadastre) |
| `preprocessing/jointure.py` | Assemble les sources : les ventes passées (`construire_base`) et un bien à estimer (`Preparateur`) |
| `modeles/base.py` | L'interface commune des modèles (entraîner, estimer, sauver) |
| `modeles/MdV_actuel.py`, `MdV_A.py`, `MdV_B.py` | Les trois modèles de valorisation |
| `modeles/modules.py` | Stress test DPE et valeur de réalisation |
| `entraineur.py` | Entraîne, mesure sur 2025, recalcule alpha et la correction du biais, sauvegarde dans `artefacts/` |
| `estimateur.py` | Estime un bien (utilisé par la plateforme, les tests et la ligne de commande) |
| `evaluation.py` | Les indicateurs (erreur moyenne, +/- 20 %, biais, couverture) |
| `artefacts/` | Modèles entraînés, recréés par `entraineur.py` : `evaluation_2025/` (appris sur 2021-2024) et `production/` (appris sur toutes les ventes) |
| `cache/` | Tables préparées, recalculables avec `python entraineur.py --recalculer` |
| `tests/` | Vérifient les chiffres de l'étude |
| `plateforme/` | Maquette Django des modèles A et B. Le lien "Une vente réelle au hasard" estime une vente 2025 avec les modèles appris sur 2021-2024 et compare l'estimation au vrai prix |

## Limites

- Pour les ventes passées, le DPE du logement vendu (`logement_fg`) est relu dans le fichier de l'étape 11 : je n'ai pas recodé l'appariement par adresse ici. Pour un bien à estimer, la classe est saisie dans le formulaire.
- Le seuil alpha suit la règle de l'étude (80e centile des largeurs de fourchette de l'année précédente). Avec 27 variables il vaut 62 % pour l'évaluation 2025 et 64 % en production, contre 65 % dans l'étude, calé sur la version à 26 variables.
- Les ajustements du modèle A bis valent 0 tant qu'ils n'ont pas été calibrés sur de vrais dossiers clients.
