"""Réglages Django de la maquette. Pas de base de données : les modèles sont des fichiers."""
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent           # plateforme/
PROJET = BASE_DIR.parent                                     # racine du dépôt
sys.path.insert(0, str(PROJET))                              # importer estimateur, config, modeles...

SECRET_KEY = "maquette-locale-non-deployee"                  # usage local uniquement
DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

INSTALLED_APPS = ["django.contrib.staticfiles", "crm"]
MIDDLEWARE = ["django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware"]
ROOT_URLCONF = "plateforme.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
}]
DATABASES = {}
LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Europe/Paris"
USE_I18N = False
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "data" / "static", BASE_DIR / "static_overrides"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
