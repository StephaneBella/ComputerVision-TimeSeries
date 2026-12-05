"""
Configuration Django — backend commun d'Oryza Global Trading (OGT).

Deux modules métier :
  * apps.rice    -> RiceScan : contrôle qualité / authentification des variétés de riz
  * apps.trading -> Market Desk : prévision glissante à 20 jours de l'action NVIDIA

Toutes les valeurs sensibles ou dépendantes de la machine sont surchargeables
via des variables d'environnement (fichier .env à côté de manage.py).
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent          # App/backend
RESEARCH_ROOT = BASE_DIR.parent.parent                     # RESEARCH_PROJECT

load_dotenv(BASE_DIR / ".env")


def env(name, default=None):
    return os.getenv(name, default)


def env_bool(name, default):
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name, default):
    return int(os.getenv(name, default))


def env_float(name, default):
    return float(os.getenv(name, default))


def env_path(name, default):
    return Path(os.getenv(name) or default).resolve()


# --------------------------------------------------------------------------- #
# Django
# --------------------------------------------------------------------------- #
SECRET_KEY = env("DJANGO_SECRET_KEY", "django-insecure-dev-only-change-me")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = [h.strip() for h in env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]

INSTALLED_APPS = [
    "apps.core",                       # en premier : sa commande runserver (port 8080) prime sur celle de staticfiles
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "apps.rice",
    "apps.trading",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": env_path("DJANGO_DB_PATH", BASE_DIR / "db.sqlite3"),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "ogt-cache"}}

# --------------------------------------------------------------------------- #
# Django REST Framework + documentation OpenAPI
# --------------------------------------------------------------------------- #
REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Accès ouvert pour la phase de test. À remplacer par une authentification
    # (token / session) avant toute mise en production.
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.FormParser",
        "rest_framework.parsers.MultiPartParser",
    ],
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Oryza Global Trading — API",
    "DESCRIPTION": (
        "Backend commun d'OGT. **RiceScan** : identification de la variété d'un grain de riz "
        "et contrôle de conformité d'un lot. **Market Desk** : prévision glissante à 20 jours "
        "de l'action NVIDIA (données Yahoo Finance)."
    ),
    "VERSION": "1.0.0",
    "COMPONENT_SPLIT_REQUEST": True,   # nécessaire pour les formulaires d'upload dans Swagger
}

# --------------------------------------------------------------------------- #
# Paramètres métier
# --------------------------------------------------------------------------- #
COMPANY_NAME = "Oryza Global Trading"

RICE = {
    # Dossier contenant DeepCNN.pt, DeepCNN_CBAM.pt, ViT_scratch.pt, normalization.json, results.json
    "MODELS_DIR": env_path("RICE_MODELS_DIR", RESEARCH_ROOT / "Applied_Computer_vision" / "Models"),
    "DEFAULT_MODEL": env("RICE_DEFAULT_MODEL", "DeepCNN_CBAM"),
    "DEVICE": env("RICE_DEVICE", "auto"),                         # auto | cpu | cuda
    "INFERENCE_BATCH_SIZE": env_int("RICE_INFERENCE_BATCH_SIZE", 64),
    # En dessous de ce score, le grain est signalé pour une vérification humaine
    "LOW_CONFIDENCE_THRESHOLD": env_float("RICE_LOW_CONFIDENCE_THRESHOLD", 0.90),
    # Pureté minimale (part des grains de la variété déclarée) pour qu'un lot soit conforme
    "DEFAULT_PURITY_THRESHOLD": env_float("RICE_DEFAULT_PURITY_THRESHOLD", 0.95),
    # Au-delà de cette part de grains incertains, un lot "conforme" passe en "à vérifier"
    "REVIEW_RATIO_THRESHOLD": env_float("RICE_REVIEW_RATIO_THRESHOLD", 0.05),
    "MAX_BATCH_IMAGES": env_int("RICE_MAX_BATCH_IMAGES", 1000),
    "MAX_ARCHIVE_UNCOMPRESSED_MB": env_int("RICE_MAX_ARCHIVE_UNCOMPRESSED_MB", 300),
}

TRADING = {
    # Dossier contenant neuralprophet_nvda.np et meta.json
    "MODELS_DIR": env_path(
        "TRADING_MODELS_DIR", RESEARCH_ROOT / "Deep_Learning_for_Time_Series" / "Notebooks" / "models"
    ),
    "MODEL_FILE": env("TRADING_MODEL_FILE", "neuralprophet_nvda.np"),
    "TICKER": "NVDA",                                            # le modèle a été entraîné sur NVDA uniquement
    "HISTORY_START": env("TRADING_HISTORY_START", "2023-01-01"),
    # Origine du tout premier cycle : dernier jour réel utilisé dans le notebook (reload_actuals).
    # Les 20 prévisions démarrent à la séance suivante. Les cycles suivants s'enchaînent normalement.
    # Mettre une valeur vide pour démarrer simplement au dernier cours disponible.
    "INITIAL_ORIGIN": env("TRADING_INITIAL_ORIGIN", "2026-11-27"),
    "MARKET_CACHE_SECONDS": env_int("TRADING_MARKET_CACHE_SECONDS", 900),
    # Bande de rendement attendu (en %) considérée comme "neutre" pour le signal indicatif
    "NEUTRAL_BAND_PCT": env_float("TRADING_NEUTRAL_BAND_PCT", 1.0),
}

# Django refuse par défaut plus de 100 fichiers par requête : on aligne sur la taille max d'un lot.
DATA_UPLOAD_MAX_NUMBER_FILES = RICE["MAX_BATCH_IMAGES"] + 10
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

# --------------------------------------------------------------------------- #
# Logs
# --------------------------------------------------------------------------- #
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "[{asctime}] {levelname} {name} — {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        name: {"level": "ERROR"}
        for name in ["cmdstanpy", "prophet", "NP", "neuralprophet", "pytorch_lightning", "lightning",
                     "lightning.pytorch", "lightning_fabric", "yfinance", "matplotlib"]
    },
}
