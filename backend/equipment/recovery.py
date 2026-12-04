"""What a warehouse does with a tool that is lost, damaged, or simply back on its shelf.

Each outcome happens at once, by a manager of the tool's warehouse, with nothing for
the holder to accept:

- ``take_back``: the tool is at its warehouse. Custody moves there, and an open loss
  report closes, because the tool turned up.
- ``found_with``: a lost tool turned up with someone. Custody moves to them, and the loss
  report closes.
- ``write_off``: a lost tool is gone. It leaves inventory, and its history keeps who had
  it last.
"""

from backend_platform.api import conflict, not_found
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from companies.access import authorize_write
from companies.audit import record_company_event
from companies.models import CompanyMembership
from companies.revisions import expect_revision

from .access import active_warehouse, lock_asset, require_warehouse_authority
from .events import asset_event_metadata
from .handoffs import current_custody, move_custody
from .models import AssetIncident, CustodyHandoff, ToolRequest
from .reconciliation import _close_incidents, _dispose

EVENTS = {
    "take_back": "equipment.reconciliation.taken_back",
    "found_with": "equipment.reconciliation.found_with",
    "write_off": "equipment.reconciliation.written_off",
}


def _cancel_pending_movement(asset, member, note):
    """A manager settling the tool overrides any transfer still waiting to be accepted."""
    now = timezone.now()
    pending = CustodyHandoff.objects.filter(asset=asset, status="pending")
    ToolRequest.objects.filter(
        pk__in=pending.exclude(tool_request=None).values("tool_request_id")
    ).update(
        status="rejected",
        decided_at=now,
        decided_by=member,
        decision_note=note,
        revision=F("revision") + 1,
    )
    pending.update(
        status="cancelled",
        resolved_at=now,
        resolved_by=member,
        resolution_note=note,
        revision=F("revision") + 1,
    )


@transaction.atomic
def recover_tool(identity, company_id, asset_id, data):
    member = authorize_write(identity, company_id, "tools.read")
    asset = lock_asset(company_id, asset_id)
    require_warehouse_authority(member, asset.responsible_warehouse_id)
    expect_revision(asset, data.expected_revision)
    if asset.lifecycle == "disposed":
        raise conflict("This tool is already disposed.", code="asset_disposed")
    lost = AssetIncident.objects.filter(
        asset=asset, kind="missing", resolved_at__isnull=True
    ).exists()
    source = current_custody(asset)
    note = data.note.strip()
    if data.outcome == "take_back":
        if source.holder_warehouse_id and not lost:
            raise conflict("This tool is already in a warehouse.", code="already_at_warehouse")
        _cancel_pending_movement(asset, member, note)
        if not source.holder_warehouse_id:
            active_warehouse(company_id, asset.responsible_warehouse_id, lock=True)
            move_custody(asset, source, warehouse_id=asset.responsible_warehouse_id)
        _close_incidents(asset, member, note or "Back at the warehouse.")
    elif data.outcome == "found_with":
        if not lost:
            raise conflict("Only a lost tool can be found.", code="asset_not_missing")
        if asset.lifecycle != "active":
            raise conflict("Only active tools can be handed to someone.", code="asset_not_active")
        holder = CompanyMembership.objects.filter(
            pk=data.membership_id,
            company_id=company_id,
            access_state="active",
            ended_at__isnull=True,
        ).first()
        if holder is None:
            raise not_found("Choose an active member of the company.")
        _cancel_pending_movement(asset, member, note)
        if source.holder_membership_id != holder.pk:
            move_custody(asset, source, member_id=holder.pk)
        _close_incidents(asset, member, note or f"Found with {holder.person.preferred_name}.")
    else:
        if not lost:
            raise conflict(
                "Only a lost tool is written off. Decommission a damaged one instead.",
                code="asset_not_missing",
            )
        if not note:
            raise conflict("Say why the tool is being written off.", code="reason_required")
        _cancel_pending_movement(asset, member, note)
        _close_incidents(asset, member, note, kinds=("missing", "damage"))
        _dispose(asset, member, note)
    asset.revision += 1
    asset.save(update_fields=["revision"])
    record_company_event(
        identity,
        company_id,
        EVENTS[data.outcome],
        asset,
        metadata=asset_event_metadata(asset, outcome=data.outcome, note=note),
    )
    return asset
