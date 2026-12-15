"""Reference data: initial categories (administrators can add more)."""
from django.db import migrations

CATEGORIES = [
    ("Books & course material", "books", "ITEM"),
    ("Electronics", "electronics", "ITEM"),
    ("Furniture & room", "furniture", "ITEM"),
    ("Clothing", "clothing", "ITEM"),
    ("Kitchen", "kitchen", "ITEM"),
    ("Other items", "other-items", "ITEM"),
    ("Tutoring", "tutoring", "SERVICE"),
    ("Printing", "printing", "SERVICE"),
    ("Hairdressing", "hairdressing", "SERVICE"),
    ("Repairs", "repairs", "SERVICE"),
    ("Other services", "other-services", "SERVICE"),
]


def create(apps, schema_editor):
    Category = apps.get_model("marketplace", "Category")
    for name, slug, kind in CATEGORIES:
        Category.objects.get_or_create(slug=slug, defaults={"name": name, "kind": kind})


class Migration(migrations.Migration):
    dependencies = [("marketplace", "0001_initial")]
    operations = [migrations.RunPython(create, migrations.RunPython.noop)]
