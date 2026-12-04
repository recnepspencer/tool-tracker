from uuid import uuid4

from backend_platform.api import conflict, forbidden, not_found
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from companies.access import authorize_write, capabilities
from companies.audit import record_company_event
from companies.models import CompanyMembership
from companies.revisions import expect_revision

from .access import active_warehouse, lock_asset, require_warehouse_authority
from .events import asset_event_metadata
from .handoffs import current_custody, ensure_transferable, move_custody
from .models import CustodyHandoff, ToolRequest


@transaction.atomic
def decide_request(identity, company_id, request_id, action, data):
    """Approving a request hands the tool over: the tool is already in the warehouse, so the
    requester holds it from that moment, with no separate pickup to accept. A coded tool was
    requested by its code, so the requester has already confirmed which unit it is."""
    reference = ToolRequest.objects.filter(company_id=company_id, pk=request_id).first()
    if reference is None:
        raise not_found("Request not found.")
    member = authorize_write(
        identity, company_id, "tools.request", related_members=[reference.requester_id]
    )
    asset = lock_asset(company_id, reference.asset_id)
    result = (
        ToolRequest.objects.select_for_update().select_related("source_custody").get(pk=request_id)
    )
    if action == "withdraw":
        if result.requester_id != member.pk:
            raise forbidden("Only the requester may withdraw.")
        target = "withdrawn"
    else:
        require_warehouse_authority(member, result.source_custody.holder_warehouse_id)
        target = "fulfilled" if action == "approve" else "rejected"
    # A retried approval finds the request handed over, or released for pickup before
    # approval handed tools over directly.
    if result.status == target or (action == "approve" and result.status == "approved"):
        return result
    expect_revision(result, data.expected_revision)
    if result.status not in {"pending", "approved"}:
        raise conflict("Request is already resolved.", code="request_resolved")
    if action == "approve":
        ensure_transferable(asset)
        source = current_custody(asset)
        if source.pk != result.source_custody_id:
            raise conflict("The tool's source custody changed.", code="stale_custody")
        active_warehouse(company_id, source.holder_warehouse_id, lock=True)
        requester = CompanyMembership.objects.filter(
            pk=result.requester_id, access_state="active", ended_at__isnull=True
        ).first()
        if requester is None or "tools.transfer" not in capabilities(requester):
            raise conflict(
                "Requester no longer has access to receive tools.", code="requester_inactive"
            )
        if CustodyHandoff.objects.filter(asset=asset, status="pending").exists():
            raise conflict("Tool already has a pending handoff.", code="handoff_pending")
        verification = "code" if asset.tool_model.requires_unit_code else ""
        now = timezone.now()
        handoff = CustodyHandoff.objects.create(
            company_id=company_id,
            asset=asset,
            source_custody=source,
            destination_membership_id=result.requester_id,
            proposed_by=member,
            tool_request=result,
            request_key=uuid4(),
            note=data.note,
            status="accepted",
            resolved_at=now,
            resolved_by=member,
            receipt_verification=verification,
        )
        move_custody(asset, source, member_id=result.requester_id, due_on=result.expected_return_on)
        record_company_event(
            identity,
            company_id,
            "equipment.handoff.accepted",
            handoff,
            metadata=asset_event_metadata(
                asset, resolution_action="approve", receipt_verification=verification
            ),
        )
    else:
        CustodyHandoff.objects.filter(tool_request=result, status="pending").update(
            status="cancelled",
            resolved_at=timezone.now(),
            resolved_by=member,
            resolution_note=data.note,
            revision=F("revision") + 1,
        )
    asset.revision += 1
    asset.save(update_fields=["revision"])
    result.status = target
    result.decided_at = timezone.now()
    result.decided_by = member
    result.decision_note = data.note
    result.revision += 1
    result.save()
    record_company_event(
        identity,
        company_id,
        "equipment.request.approved" if action == "approve" else f"equipment.request.{target}",
        result,
        metadata=asset_event_metadata(asset),
    )
    return result
