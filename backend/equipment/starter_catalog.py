"""The categories a new electrical contractor starts with.

Only categories: the shop adds the tool models it actually owns.
"""

STARTER_CATEGORIES = [
    "Trailers",
    "Tractors",
    "Gas powered tools",
    "Power tools",
    "Label makers",
    "Specialty tools",
    "Ladders and scaffold",
    "Benders",
    "Hot boxes and heat blankets",
    "Rack-A-Tiers",
    "Spoolers",
    "Carts",
    "Tuggers",
    "Job boxes",
]


def add_starter_catalog(company_id, category_model, tool_model=None):
    """Add any starter category the company doesn't already have, matched by name.

    Takes the model class so a data migration can pass its historical one.
    """
    existing = {
        name.casefold()
        for name in category_model.objects.filter(company_id=company_id).values_list(
            "name", flat=True
        )
    }
    category_model.objects.bulk_create(
        category_model(company_id=company_id, name=name)
        for name in STARTER_CATEGORIES
        if name.casefold() not in existing
    )


# Leaves first, so nothing a later delete needs is still protected.
TOOL_DATA = [
    "IncidentAttachment",
    "HandoffAttachment",
    "ReconciliationAttachment",
    "ServiceEventAttachment",
    "ReconciliationCase",
    "AssetLifecycleEvent",
    "AssetServiceEvent",
    "CustodyHandoff",
    "ToolRequest",
    "AssetIncident",
    "EquipmentSubmission",
    "ReturnExtension",
    "CustodyPeriod",
    "ToolAsset",
    "ToolModel",
    "ToolCategory",
]


def start_catalog_over():
    """Clear every company's tools, history and catalog, then give each the starter categories.

    Companies, people, warehouses and jobs stay. For testing databases only.
    """
    from django.apps import apps
    from django.db import transaction

    category_model = apps.get_model("equipment", "ToolCategory")
    with transaction.atomic():
        for name in TOOL_DATA:
            apps.get_model("equipment", name).objects.all().delete()
        for company_id in apps.get_model("companies", "Company").objects.values_list(
            "pk", flat=True
        ):
            add_starter_catalog(company_id, category_model)
