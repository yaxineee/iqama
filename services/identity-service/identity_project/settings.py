"""Identity & Access service settings.

Centralised authentication (course: "Authentification, JWT, Group, User et
Permission"): this is the only service that stores accounts and passwords and
the only one that issues JWTs. Other services validate those tokens.
"""
from pathlib import Path

from iqama_common.conf import (
    env,
    env_bool,
    env_list,
    load_dotenv,
    logging_settings,
    rest_framework_settings,
    simple_jwt_settings,
    sqlite_database,
)

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SERVICE_NAME = "identity"
SERVICE_VERSION = "1.0.0"
SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-identity-secret-key")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "*")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "drf_spectacular",
    "iqama_common",
    "accounts",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "identity_project.urls"
WSGI_APPLICATION = "identity_project.wsgi.application"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True, "OPTIONS": {}}]

DATABASES = sqlite_database(BASE_DIR)
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Identity owns the users, so it uses the DB-backed JWT authentication
# (a suspended account is refused immediately here).
REST_FRAMEWORK = rest_framework_settings([
    "rest_framework_simplejwt.authentication.JWTAuthentication",
    "iqama_common.service_auth.ServiceTokenAuthentication",
])
SIMPLE_JWT = simple_jwt_settings()
SIMPLE_JWT.pop("TOKEN_USER_CLASS")
SERVICE_JWT_KEY = env("SERVICE_JWT_KEY")

REGISTRY_URL = env("REGISTRY_URL", "http://127.0.0.1:8500")
REGISTRY_AUTO_REGISTER = env_bool("REGISTRY_AUTO_REGISTER", True)

# Services that own user-generated data and must purge it when an account is deleted.
USER_DATA_SERVICES = env_list(
    "USER_DATA_SERVICES", "marketplace,jobs,lost-found,mental-health,residence,events"
)

SPECTACULAR_SETTINGS = {
    "TITLE": "IQAMA Identity API",
    "VERSION": SERVICE_VERSION,
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "PREPROCESSING_HOOKS": ["iqama_common.schema.exclude_internal"],
}

LOGGING = logging_settings(SERVICE_NAME)
