import os
import sys

from django.apps import AppConfig


def is_serving_process():
    """True only in the process that actually serves HTTP (not migrate/test/autoreload parent)."""
    argv = " ".join(sys.argv)
    if "gunicorn" in sys.argv[0] or "gunicorn" in argv:
        return True
    if len(sys.argv) > 1 and sys.argv[1] == "runserver":
        return os.environ.get("RUN_MAIN") == "true" or "--noreload" in sys.argv
    return False


class IqamaCommonConfig(AppConfig):
    name = "iqama_common"
    verbose_name = "IQAMA chassis"

    def ready(self):
        from django.conf import settings

        if "drf_spectacular" in settings.INSTALLED_APPS:
            from . import schema  # noqa: F401  (registers the OpenAPI auth extensions)

        if getattr(settings, "REGISTRY_AUTO_REGISTER", False) and is_serving_process():
            from .registry import start_registration

            start_registration()
