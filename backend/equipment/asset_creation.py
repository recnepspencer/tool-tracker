"""Internal persistence operation; registration authorization belongs to its caller."""

from django.db import transaction
from django.utils import timezone

from equipment.models import CustodyPeriod, ToolAsset
from equipment.unit_codes import claim_unit_code


@transaction.atomic
def create_asset_at_warehouse(*, company, tool_model, warehouse, registered_by, unit_code=None):
    """Commit both initial records or neither; never repair existing custody implicitly."""
    asset = ToolAsset.objects.create(
        company=company,
        tool_model=tool_model,
        origin_warehouse=warehouse,
        responsible_warehouse=warehouse,
        registered_by=registered_by,
        unit_code=claim_unit_code(company.pk, unit_code),
    )
    CustodyPeriod.objects.create(
        company=company, asset=asset, holder_warehouse=warehouse, starts_at=timezone.now()
    )
    return asset
