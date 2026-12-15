"""API Gateway settings. Single entry point for the frontend; it has NO database:
routing state comes from the Service Registry, identity from the JWT."""
from pathlib import Path

from iqama_common.conf import env, env_bool, env_list, load_dotenv, logging_settings, simple_jwt_settings

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SERVICE_NAME = "gateway"
SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-gateway-secret-key")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "*")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "iqama_common",
    "gateway",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "gateway.middleware.SecurityHeadersMiddleware",
]
ROOT_URLCONF = "gateway_project.urls"
WSGI_APPLICATION = "gateway_project.wsgi.application"
DATABASES = {}
USE_TZ = True
TIME_ZONE = "UTC"
APPEND_SLASH = False
DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024

SIMPLE_JWT = simple_jwt_settings()
SERVICE_JWT_KEY = env("SERVICE_JWT_KEY")
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["iqama_common.auth.StatelessJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "EXCEPTION_HANDLER": "iqama_common.exceptions.exception_handler",
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "UNAUTHENTICATED_USER": None,
}

REGISTRY_URL = env("REGISTRY_URL", "http://127.0.0.1:8500")
REGISTRY_AUTO_REGISTER = False

# URL prefix (first segment after /api/v1/) -> service name in the registry.
GATEWAY_ROUTES = {
    "auth": "identity",
    "users": "identity",
    "marketplace": "marketplace",
    "jobs": "jobs",
    "lost-found": "lost-found",
    "wellbeing": "mental-health",
    "residence": "residence",
    "events": "events",
}
GATEWAY_TIMEOUT = float(env("GATEWAY_TIMEOUT", "10"))
LOGIN_RATE_LIMIT = int(env("LOGIN_RATE_LIMIT", "10"))  # attempts per minute and per IP

FRONTEND_DIR = Path(env("FRONTEND_DIR", str(BASE_DIR.parent / "frontend")))

LOGGING = logging_settings(SERVICE_NAME)
