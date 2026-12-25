"""
Paramètres du projet Brigi+ Chat.

Conforme au CDC v2.0 :
- SEC-01 : django.contrib.admin n'est PAS dans INSTALLED_APPS (aucune UI admin Django exposée).
- SEC-02 : préfixe d'administration maison défini par variable d'environnement.
- SEC-09 : DEBUG, SECRET_KEY, ALLOWED_HOSTS et secrets via variables d'environnement (.env, jamais commité).
- SEC-07 : cookies de session et CSRF sécurisés.
- SEC-10 : en-têtes de sécurité (CSP, nosniff, anti-clickjacking, referrer-policy).
"""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


# --- Cœur -------------------------------------------------------------

SECRET_KEY = os.environ.get("SECRET_KEY", "")
DEBUG = env_bool("DEBUG", False)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "127.0.0.1,localhost")

if not SECRET_KEY:
    if DEBUG:
        # Clé de secours UNIQUEMENT pour le développement local sans .env.
        SECRET_KEY = "dev-only-secret-key-ne-jamais-utiliser-en-production"
    else:
        raise RuntimeError(
            "SECRET_KEY manquante : définissez-la dans votre fichier .env (voir .env.example)."
        )

# Préfixe d'administration maison (SEC-02) : jamais 'admin', jamais codé en dur ailleurs.
ADMIN_URL_PREFIX = os.environ.get("ADMIN_URL_PREFIX", "gestion-interne-7f3a")


# --- Applications -------------------------------------------------------

INSTALLED_APPS = [
    # SEC-01 : volontairement SANS "django.contrib.admin".
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # Applications du projet (architecture imposée section 3.1).
    "noyau",
    "comptes",
    "social",
    "messagerie",
    "notifications",
    "administration",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Sert les fichiers statiques directement par l'appli en production (pas de Nginx séparé
    # nécessaire sur des hébergeurs type Render/Railway) — sans dépendance système ajoutée.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Middlewares maison (noyau) : en-têtes de sécurité + traçage de présence.
    "noyau.middleware.EnTetesSecuriteMiddleware",
    "noyau.middleware.DernierActiviteMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "noyau.context_processors.theme_et_notifications",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# --- Base de données ------------------------------------------------------
# SQLite en développement, PostgreSQL en production (section 3.1).
#
# DATABASE_URL (format postgres://user:password@host:port/nom) est reconnue en priorité :
# c'est la variable que des hébergeurs comme Render fournissent automatiquement quand on relie
# une base PostgreSQL managée à un service web, sans rien à recopier à la main.

_database_url = os.environ.get("DATABASE_URL", "")

if _database_url:
    from urllib.parse import urlsplit

    _parsed = urlsplit(_database_url)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": _parsed.path.lstrip("/"),
            "USER": _parsed.username or "",
            "PASSWORD": _parsed.password or "",
            "HOST": _parsed.hostname or "",
            "PORT": str(_parsed.port or "5432"),
            "CONN_MAX_AGE": 60,
            "OPTIONS": {"sslmode": os.environ.get("DB_SSLMODE", "require")},
        }
    }
elif env_bool("USE_POSTGRES", False):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DB_NAME", "brigiplus"),
            "USER": os.environ.get("DB_USER", "brigiplus"),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "localhost"),
            "PORT": os.environ.get("DB_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }


# --- Authentification -------------------------------------------------

AUTH_USER_MODEL = "comptes.Utilisateur"

# SEC-05 : longueur minimale différenciée gérée dans noyau/validation.py
# (8 caractères client, 12 admin) ; ces validateurs Django restent en filet de sécurité.
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "comptes:connexion"
LOGIN_REDIRECT_URL = "social:fil_actualite"
LOGOUT_REDIRECT_URL = "comptes:connexion"


# --- Internationalisation -----------------------------------------------

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Africa/Brazzaville"
USE_I18N = True
USE_TZ = True


# --- Fichiers statiques et médias ----------------------------------------

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # Fichiers statiques compressés + hachés dans leur nom (cache long terme sûr) en prod ;
    # en DEBUG, WhiteNoise sert les fichiers tels quels (pas besoin de collectstatic).
    "staticfiles": {
        "BACKEND": (
            "whitenoise.storage.CompressedManifestStaticFilesStorage"
            if not DEBUG
            else "django.contrib.staticfiles.storage.StaticFilesStorage"
        ),
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# --- Téléversements (SEC-13) ---------------------------------------------

MAX_IMAGE_SIZE_BYTES = 2 * 1024 * 1024          # 2 Mo par image
MAX_CUMULATIVE_POST_IMAGES_BYTES = 8 * 1024 * 1024  # 8 Mo cumulés / publication
ALLOWED_IMAGE_CONTENT_TYPES = ["image/jpeg", "image/png"]


# --- Sécurité des sessions et CSRF (SEC-07, SEC-08) -----------------------

SESSION_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14  # 14 jours (clients)
SESSION_EXPIRE_AT_BROWSER_CLOSE = False

CSRF_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False  # le JS maison doit lire le jeton pour les requêtes AJAX (SEC-08)

# Domaines autorisés à soumettre des formulaires (ex. https://brigiplus.onrender.com).
# Rempli via .env en production ; vide en développement (http://127.0.0.1 n'en a pas besoin).
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "")

# Session admin : expiration à 30 min d'inactivité (SEC-06 / ADM-ACC-04), gérée par
# DernierActiviteMiddleware + vérification dans administration/decorators.py.
ADMIN_SESSION_IDLE_TIMEOUT = 60 * 30

# SEC-04 : anti force-brute (voir comptes/securite.py)
BRUTE_FORCE_MAX_ECHECS = 5
BRUTE_FORCE_BLOCAGE_SECONDES = 15 * 60


# --- En-têtes de sécurité (SEC-09, SEC-10) --------------------------------

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

if not DEBUG:
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
else:
    SECURE_SSL_REDIRECT = False
    SECURE_HSTS_SECONDS = 0

# CSP appliquée par noyau.middleware.EnTetesSecuriteMiddleware (pas de dépendance externe).
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "img-src 'self' data:; "
    "style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self';"
)


# Note : les pages d'erreur personnalisées (SEC-17, CLI-ERR) sont déclarées
# dans config/urls.py via handler400 / handler403 / handler404 / handler500,
# seul emplacement que Django lit réellement pour ces handlers.


# --- Journalisation (SEC-17) ---------------------------------------------

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {"class": "logging.StreamHandler"},
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
        "brigiplus.audit": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
