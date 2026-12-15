from django.apps import AppConfig
from django.db.models.signals import post_migrate


def create_role_groups(sender, **kwargs):
    """Course pattern: one Django Group per application role, created automatically."""
    from django.contrib.auth.models import Group

    from .models import Role

    for role in Role.values:
        Group.objects.get_or_create(name=role)


class AccountsConfig(AppConfig):
    name = "accounts"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        post_migrate.connect(create_role_groups, sender=self)
