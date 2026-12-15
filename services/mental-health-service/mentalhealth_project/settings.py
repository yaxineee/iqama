"""Mental Health and Well being service settings. This Django project is deployed on its own and owns its own SQLite database."""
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

SERVICE_NAME = "mental-health"
SERVICE_VERSION = "1.0.0"
SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-mental-health-secret-key")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "*")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "django_filters",
    "drf_spectacular",
    "iqama_common",
    "wellbeing",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "mentalhealth_project.urls"
WSGI_APPLICATION = "mentalhealth_project.wsgi.application"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True, "OPTIONS": {}}]

# Database: one SQLite file owned exclusively by this service.
DATABASES = sqlite_database(BASE_DIR)
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"

# Authentication: stateless validation of Identity-issued JWTs + internal service tokens.
# The user table is NOT duplicated here: users are known by their id and token claims.
REST_FRAMEWORK = rest_framework_settings([
    "iqama_common.auth.StatelessJWTAuthentication",
    "iqama_common.service_auth.ServiceTokenAuthentication",
])
SIMPLE_JWT = simple_jwt_settings()
SERVICE_JWT_KEY = env("SERVICE_JWT_KEY")

# Service registry
REGISTRY_URL = env("REGISTRY_URL", "http://127.0.0.1:8500")
REGISTRY_AUTO_REGISTER = env_bool("REGISTRY_AUTO_REGISTER", True)

SPECTACULAR_SETTINGS = {
    "TITLE": "IQAMA Mental Health and Well being API",
    "VERSION": SERVICE_VERSION,
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "PREPROCESSING_HOOKS": ["iqama_common.schema.exclude_internal"],
}

LOGGING = logging_settings(SERVICE_NAME)
