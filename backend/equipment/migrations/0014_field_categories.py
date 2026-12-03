from django.db import migrations


class Migration(migrations.Migration):
    """Once regrouped the old starter models; 0015 replaced the catalog outright."""

    dependencies = [
        ("equipment", "0013_code_for_every_tool"),
    ]

    operations = []
