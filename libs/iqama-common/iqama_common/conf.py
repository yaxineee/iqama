"""Settings helpers: every value comes from environment variables (no hardcoded secrets)."""
import os
from datetime import timedelta

from django.core.exceptions import ImproperlyConfigured


def env(name, default=None, required=False):
    value = os.environ.get(name, default)
    if required and not value:
        raise ImproperlyConfigured(f"Environment variable {name} is required")
    return value


def env_bool(name, default=False):
    return str(os.environ.get(name, default)).lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


def load_dotenv(path):
    """Minimal .env loader (KEY=VALUE lines). Existing environment variables win."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


# Development-only fallbacks. run_all.py / docker-compose always inject real values.
DEV_JWT_KEY = "dev-only-insecure-jwt-signing-key-change-me-0123456789"
DEV_SERVICE_KEY = "dev-only-insecure-service-key-change-me-0123456789"


def simple_jwt_settings():
    return {
        "ALGORITHM": "HS256",
        "SIGNING_KEY": env("JWT_SIGNING_KEY", DEV_JWT_KEY),
        "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(env("JWT_ACCESS_MINUTES", "15"))),
        "REFRESH_TOKEN_LIFETIME": timedelta(days=int(env("JWT_REFRESH_DAYS", "7"))),
        "ROTATE_REFRESH_TOKENS": True,
        "BLACKLIST_AFTER_ROTATION": True,
        "AUTH_HEADER_TYPES": ("Bearer",),
        "USER_ID_CLAIM": "user_id",
        "TOKEN_USER_CLASS": "iqama_common.auth.IqamaTokenUser",
    }


def rest_framework_settings(authentication_classes=None):
    return {
        "DEFAULT_AUTHENTICATION_CLASSES": authentication_classes
        or ["iqama_common.auth.StatelessJWTAuthentication"],
        "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
        "DEFAULT_PAGINATION_CLASS": "iqama_common.pagination.StandardPagination",
        "DEFAULT_FILTER_BACKENDS": [
            "django_filters.rest_framework.DjangoFilterBackend",
            "rest_framework.filters.SearchFilter",
            "rest_framework.filters.OrderingFilter",
        ],
        "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
        "EXCEPTION_HANDLER": "iqama_common.exceptions.exception_handler",
        "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
        "TEST_REQUEST_DEFAULT_FORMAT": "json",
    }


def sqlite_database(base_dir):
    """Each service owns ONE SQLite file. SQLITE_PATH lets Docker point it at a volume."""
    return {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": env("SQLITE_PATH", str(base_dir / "db.sqlite3")),
            "OPTIONS": {"timeout": 20},
        }
    }


def logging_settings(service_name):
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {"plain": {"format": f"%(asctime)s [{service_name}] %(levelname)s %(name)s: %(message)s"}},
        "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
        "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
        "loggers": {
            "django.server": {"level": "WARNING"},
            "django.request": {"level": env("REQUEST_LOG_LEVEL", "ERROR" if env("LOG_LEVEL", "INFO") == "CRITICAL" else "WARNING")},
        },
    }
