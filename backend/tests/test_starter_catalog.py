from companies.models import Company
from equipment.models import ToolCategory, ToolModel
from equipment.starter_catalog import STARTER_CATEGORIES, add_starter_catalog


def test_a_company_starts_with_categories_and_no_models(db):
    company = Company.objects.create(name="New company")
    ToolCategory.objects.create(company=company, name="trailers")

    add_starter_catalog(company.pk, ToolCategory)
    add_starter_catalog(company.pk, ToolCategory)

    names = list(ToolCategory.objects.filter(company=company).values_list("name", flat=True))
    assert len(names) == len(STARTER_CATEGORIES)
    assert {n.casefold() for n in names} == {n.casefold() for n in STARTER_CATEGORIES}
    assert not ToolModel.objects.filter(company=company).exists()


def test_starting_over_clears_tools_and_keeps_the_company(db, settings):
    settings.NELSON_ENVIRONMENT = "testing"
    from django.core.management import call_command

    from equipment.models import CustodyPeriod, ToolAsset, Warehouse
    from review_seed.scenarios import seed_review_scenarios

    seed_review_scenarios("review-password-123")
    assert ToolAsset.objects.exists()
    warehouses = Warehouse.objects.count()

    call_command("start_catalog_over", "--delete-every-tool")

    assert not ToolAsset.objects.exists() and not CustodyPeriod.objects.exists()
    assert not ToolModel.objects.exists()
    assert Warehouse.objects.count() == warehouses
    for company in Company.objects.all():
        names = set(ToolCategory.objects.filter(company=company).values_list("name", flat=True))
        assert names == set(STARTER_CATEGORIES)


def test_starting_over_refuses_outside_testing(db, settings):
    import pytest
    from django.core.management import CommandError, call_command

    settings.DEBUG = False
    settings.NELSON_ENVIRONMENT = "production"
    with pytest.raises(CommandError):
        call_command("start_catalog_over", "--delete-every-tool")
