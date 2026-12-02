from django.db import migrations

from equipment.starter_catalog import regroup_starter_catalog


def regroup_existing_companies(apps, schema_editor):
    """Move every company's starter models into the field's category names and add what's new."""
    company_model = apps.get_model("companies", "Company")
    category_model = apps.get_model("equipment", "ToolCategory")
    tool_model = apps.get_model("equipment", "ToolModel")
    for company_id in company_model.objects.values_list("pk", flat=True):
        regroup_starter_catalog(company_id, category_model, tool_model)


class Migration(migrations.Migration):
    dependencies = [
        ("equipment", "0013_code_for_every_tool"),
    ]

    operations = [
        migrations.RunPython(regroup_existing_companies, migrations.RunPython.noop),
    ]
