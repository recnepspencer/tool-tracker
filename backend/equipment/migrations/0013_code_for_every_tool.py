import secrets

from django.db import migrations, models

ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def give_every_tool_a_code(apps, schema_editor):
    asset_model = apps.get_model("equipment", "ToolAsset")
    taken = set(
        asset_model.objects.filter(unit_code__isnull=False).values_list("company_id", "unit_code")
    )
    missing = list(asset_model.objects.filter(unit_code__isnull=True).only("pk", "company_id"))
    for asset in missing:
        while True:
            code = "".join(secrets.choice(ALPHABET) for _ in range(4))
            if (asset.company_id, code) not in taken:
                break
        taken.add((asset.company_id, code))
        asset.unit_code = code
    asset_model.objects.bulk_update(missing, ["unit_code"], batch_size=500)


class Migration(migrations.Migration):
    dependencies = [("equipment", "0012_unit_codes")]

    operations = [
        migrations.RunPython(give_every_tool_a_code, migrations.RunPython.noop),
        # The deferred custody checks on these rows must run before the table can be altered.
        migrations.RunSQL(
            "SET CONSTRAINTS ALL IMMEDIATE; SET CONSTRAINTS ALL DEFERRED;",
            migrations.RunSQL.noop,
        ),
        migrations.RemoveConstraint(model_name="toolasset", name="asset_unit_code_unique"),
        migrations.RemoveConstraint(model_name="toolasset", name="asset_unit_code_valid"),
        migrations.AlterField(
            model_name="toolasset",
            name="unit_code",
            field=models.CharField(max_length=12),
        ),
        migrations.AddConstraint(
            model_name="toolasset",
            constraint=models.UniqueConstraint(
                fields=("company", "unit_code"), name="asset_unit_code_unique"
            ),
        ),
        migrations.AddConstraint(
            model_name="toolasset",
            constraint=models.CheckConstraint(
                condition=models.Q(("unit_code__regex", "^[A-Z0-9][A-Z0-9-]{1,11}$")),
                name="asset_unit_code_valid",
            ),
        ),
    ]
