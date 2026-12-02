from companies.models import Company
from equipment.models import ToolCategory, ToolModel
from equipment.starter_catalog import STARTER_CATALOG, regroup_starter_catalog


def names(company):
    return set(ToolCategory.objects.filter(company=company).values_list("name", flat=True))


def test_regrouping_moves_starter_models_and_keeps_the_company_s_own(db):
    company = Company.objects.create(name="Older company")
    wire = ToolCategory.objects.create(company=company, name="Wire pulling")
    lasers = ToolCategory.objects.create(company=company, name="Layout and lasers")
    own = ToolCategory.objects.create(company=company, name="Drills")
    puller = ToolModel.objects.create(
        company=company, category=wire, name="Small cable puller", manufacturer="Greenlee"
    )
    custom = ToolModel.objects.create(company=company, category=wire, name="Our own puller")
    laser = ToolModel.objects.create(company=company, category=lasers, name="Rotary laser")
    # A starter model the company moved into its own category stays where they put it.
    drill = ToolModel.objects.create(company=company, category=own, name="Cordless hammer drill")

    regroup_starter_catalog(company.pk, ToolCategory, ToolModel)

    puller.refresh_from_db()
    laser.refresh_from_db()
    drill.refresh_from_db()
    custom.refresh_from_db()
    assert puller.category.name == "Tuggers" and puller.revision == 2
    assert laser.category.name == "Specialty tools"
    assert drill.category == own
    # The retired category keeps the model only it knows, and the emptied one is removed.
    assert custom.category == wire
    assert "Layout and lasers" not in names(company)
    assert names(company) >= set(STARTER_CATALOG) | {"Drills", "Wire pulling"}
    starter_models = sum(len(entries) for entries in STARTER_CATALOG.values())
    assert ToolModel.objects.filter(company=company).count() == starter_models + 1

    regroup_starter_catalog(company.pk, ToolCategory, ToolModel)
    assert ToolModel.objects.filter(company=company).count() == starter_models + 1
