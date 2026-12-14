from django.db import migrations


def add(apps, schema_editor):
    Category = apps.get_model("events", "Category")
    for name in ("Concert", "Conference", "Workshop"):
        Category.objects.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [("events", "0001_initial")]
    operations = [migrations.RunPython(add, migrations.RunPython.noop)]
