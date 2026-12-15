from django.apps import AppConfig


class RegistryConfig(AppConfig):
    name = "registry"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        from django.conf import settings

        from iqama_common.apps import is_serving_process

        if settings.HEALTH_CHECK_ENABLED and is_serving_process():
            from .health import start_health_checker

            start_health_checker()
