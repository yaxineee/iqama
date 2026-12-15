"""Reference data: initial resource categories (administrators can add more)."""
from django.db import migrations

CATEGORIES = [
    ("Stress & exams", "stress", 1),
    ("Sleep", "sleep", 2),
    ("Study balance", "study-balance", 3),
    ("Social life & loneliness", "social-life", 4),
    ("Useful contacts", "contacts", 5),
]


def create(apps, schema_editor):
    Category = apps.get_model("wellbeing", "ResourceCategory")
    for name, slug, order in CATEGORIES:
        Category.objects.get_or_create(slug=slug, defaults={"name": name, "order": order})


class Migration(migrations.Migration):
    dependencies = [("wellbeing", "0001_initial")]
    operations = [migrations.RunPython(create, migrations.RunPython.noop)]
