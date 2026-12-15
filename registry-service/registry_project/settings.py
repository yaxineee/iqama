"""Service Registry settings. Infrastructure service, separate from the six business services."""
from pathlib import Path

from iqama_common.conf import env, env_bool, env_list, load_dotenv, logging_settings, rest_framework_settings, sqlite_database

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SERVICE_NAME = "registry"
SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-registry-secret-key")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "*")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "iqama_common",
    "registry",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "registry_project.urls"
WSGI_APPLICATION = "registry_project.wsgi.application"
DATABASES = sqlite_database(BASE_DIR)
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"

REST_FRAMEWORK = rest_framework_settings(["iqama_common.service_auth.ServiceTokenAuthentication"])
REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"] = ["iqama_common.permissions.IsInternalService"]
REST_FRAMEWORK["DEFAULT_FILTER_BACKENDS"] = []
REST_FRAMEWORK.pop("DEFAULT_SCHEMA_CLASS")
REST_FRAMEWORK["UNAUTHENTICATED_USER"] = None
SERVICE_JWT_KEY = env("SERVICE_JWT_KEY")

# Health checking (same idea as Consul HTTP checks in the course)
HEALTH_CHECK_ENABLED = env_bool("HEALTH_CHECK_ENABLED", True)
HEALTH_CHECK_INTERVAL = int(env("HEALTH_CHECK_INTERVAL", "10"))
HEALTH_CHECK_TIMEOUT = float(env("HEALTH_CHECK_TIMEOUT", "2"))
FAILURES_BEFORE_DOWN = int(env("FAILURES_BEFORE_DOWN", "2"))
HEARTBEAT_TTL = int(env("HEARTBEAT_TTL", "45"))
DEREGISTER_AFTER = int(env("DEREGISTER_AFTER", "300"))

LOGGING = logging_settings(SERVICE_NAME)
