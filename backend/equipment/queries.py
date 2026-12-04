from backend_platform.api import not_found
from django.db.models import Exists, OuterRef, Q, Subquery
from django.utils import timezone

from companies.access import capabilities, require_member

from .models import (
    AssetIncident,
    CustodyHandoff,
    CustodyPeriod,
    ReturnExtension,
    ToolAsset,
    ToolRequest,
)


def assets_with_availability(company_id):
    custody = CustodyPeriod.objects.filter(
        asset_id=OuterRef("pk"), ends_at__isnull=True, starts_at__lte=timezone.now()
    )
    missing = AssetIncident.objects.filter(
        asset_id=OuterRef("pk"), kind="missing", resolved_at__isnull=True
    )
    return (
        ToolAsset.objects.filter(company_id=company_id)
        .select_related("tool_model__category", "responsible_warehouse", "origin_warehouse")
        .annotate(
            current_custody_id=Subquery(custody.values("id")[:1]),
            current_custody_started_at=Subquery(custody.values("starts_at")[:1]),
            warehouse_id=Subquery(custody.values("holder_warehouse_id")[:1]),
            holder_membership_id=Subquery(custody.values("holder_membership_id")[:1]),
            holder_name=Subquery(custody.values("holder_membership__person__preferred_name")[:1]),
            holder_access_state=Subquery(custody.values("holder_membership__access_state")[:1]),
            holder_ended_at=Subquery(custody.values("holder_membership__ended_at")[:1]),
            warehouse_name=Subquery(custody.values("holder_warehouse__name")[:1]),
            due_on=Subquery(custody.values("due_on")[:1]),
            pending_extension_until=Subquery(
                ReturnExtension.objects.filter(
                    custody__asset_id=OuterRef("pk"),
                    custody__ends_at__isnull=True,
                    status="pending",
                ).values("requested_until")[:1]
            ),
            pending_handoff_id=Subquery(
                CustodyHandoff.objects.filter(asset_id=OuterRef("pk"), status="pending").values(
                    "id"
                )[:1]
            ),
            # Whoever asked first for a tool still in the warehouse; it isn't free to take.
            requested_by_name=Subquery(
                ToolRequest.objects.filter(asset_id=OuterRef("pk"), status="pending")
                .order_by("requested_at")
                .values("requester__person__preferred_name")[:1]
            ),
            warehouse_archived_at=Subquery(custody.values("holder_warehouse__archived_at")[:1]),
            is_missing=Exists(missing),
        )
    )


def unavailable_reason(asset):
    if asset.lifecycle != "active":
        return "asset_not_active"
    if asset.is_missing:
        return "asset_missing"
    if asset.serviceability != "serviceable":
        return "asset_not_serviceable"
    if asset.warehouse_id is None:
        return "asset_not_at_warehouse"
    if asset.warehouse_archived_at is not None:
        return "warehouse_archived"
    return None


def list_assets(
    identity,
    company_id,
    *,
    limit,
    offset,
    search="",
    warehouse_id=None,
    holder_membership_id=None,
    unit_code="",
):
    member = require_member(identity, company_id, "tools.read")
    sensitive = "tools.manage" in capabilities(member)
    query = assets_with_availability(company_id)
    if search:
        text = search[:200]
        query = query.filter(
            (
                Q(serial_number__icontains=text) | Q(unit_code__iexact=text)
                if sensitive
                else Q(unit_code__iexact=text, tool_model__requires_unit_code=False)
            )
            | Q(tool_model__name__icontains=text)
            | Q(tool_model__manufacturer__icontains=text)
            | Q(tool_model__model_number__icontains=text)
        )
    if unit_code:
        # Whoever is holding the tool can read its label, so anyone may look a code up.
        query = query.filter(unit_code=unit_code.strip().upper()[:12])
    if warehouse_id:
        query = query.filter(warehouse_id=warehouse_id)
    if holder_membership_id:
        query = query.filter(holder_membership_id=holder_membership_id)
    rows = list(
        query.order_by("tool_model__name", "registered_at", "id")[offset : offset + limit + 1]
    )
    return {
        "items": [
            asset_view(asset, sensitive=sensitive, viewer_id=member.pk) for asset in rows[:limit]
        ],
        "next_offset": offset + limit if len(rows) > limit else None,
    }


def asset_view(asset, *, sensitive=False, viewer_id=None):
    reason = unavailable_reason(asset)
    # Codes are read off the label in person. The app shows one only to managers and to
    # whoever holds the tool now.
    shows_code = sensitive or (viewer_id is not None and asset.holder_membership_id == viewer_id)
    return {
        "id": asset.id,
        "serial_number": asset.serial_number if sensitive else None,
        "unit_code": asset.unit_code if shows_code else None,
        "requires_unit_code": asset.tool_model.requires_unit_code,
        "acquisition_date": asset.acquisition_date if sensitive else None,
        "acquisition_cost": format(asset.acquisition_cost, ".2f")
        if sensitive and asset.acquisition_cost is not None
        else None,
        "notes": asset.notes,
        "tool_model_id": asset.tool_model_id,
        "category_id": asset.tool_model.category_id,
        "category_name": asset.tool_model.category.name,
        "custody_started_at": asset.current_custody_started_at,
        "name": asset.tool_model.name,
        "manufacturer": asset.tool_model.manufacturer,
        "model_number": asset.tool_model.model_number,
        "lifecycle": asset.lifecycle,
        "serviceability": asset.serviceability,
        "missing": asset.is_missing,
        "warehouse_id": asset.warehouse_id,
        "requestable": reason is None,
        "unavailable_reason": reason,
        "revision": asset.revision,
        "holder_membership_id": asset.holder_membership_id,
        "holder_name": asset.holder_name,
        "holder_access_state": asset.holder_access_state,
        "holder_ended_at": asset.holder_ended_at,
        "warehouse_name": asset.warehouse_name,
        "origin_warehouse_id": asset.origin_warehouse_id,
        "origin_warehouse_name": asset.origin_warehouse.name,
        "responsible_warehouse_id": asset.responsible_warehouse_id,
        "responsible_warehouse_name": asset.responsible_warehouse.name,
        "pending_handoff_id": asset.pending_handoff_id,
        "requested_by_name": asset.requested_by_name if asset.warehouse_id else None,
        "storage_location": asset.storage_location,
        "due_on": asset.due_on if asset.holder_membership_id else None,
        "overdue": bool(
            asset.holder_membership_id and asset.due_on and asset.due_on < timezone.localdate()
        ),
        "pending_extension_until": asset.pending_extension_until,
        "registration_photo_id": asset.registration_photo_id,
    }


def read_request(identity, company_id, request_id):
    member = require_member(identity, company_id, "tools.request")
    result = (
        ToolRequest.objects.select_related("source_custody", "requester__person")
        .filter(pk=request_id, company_id=company_id, requester=member)
        .first()
    )
    if result is None:
        raise not_found("Tool request not found.")
    return result
