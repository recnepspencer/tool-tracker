from equipment.models import AssetIncident, CustodyPeriod, ToolAsset
from tests.test_custody_workflows import custody, request_and_approve  # noqa: F401


def held(ctx):
    """The worker holds the first tool, approved out of the warehouse."""
    request_and_approve(ctx)
    asset = ctx.world.assets[0]
    asset.refresh_from_db()
    return asset


def report_lost(ctx, asset):
    response = ctx.worker.post(
        f"{ctx.base}/tools/{asset.pk}/incidents",
        {"expected_revision": asset.revision, "kind": "missing", "description": "Left on site"},
        content_type="application/json",
    )
    assert response.status_code in (200, 201), response.content
    asset.refresh_from_db()


def recover(ctx, asset, outcome, client=None, **extra):
    asset.refresh_from_db()
    return (client or ctx.manager).post(
        f"{ctx.base}/tools/{asset.pk}/recover",
        {"expected_revision": asset.revision, "outcome": outcome, **extra},
        content_type="application/json",
    )


def holder(asset):
    return CustodyPeriod.objects.get(asset=asset, ends_at__isnull=True)


def test_a_manager_takes_a_held_tool_back_at_once(custody):  # noqa: F811
    ctx = custody
    asset = held(ctx)
    assert recover(ctx, asset, "take_back", client=ctx.worker).status_code == 403
    response = recover(ctx, asset, "take_back", note="Dropped off damaged")
    assert response.status_code == 200, response.content
    assert holder(asset).holder_warehouse == ctx.world.warehouse
    assert response.json()["requestable"] is True
    again = recover(ctx, asset, "take_back")
    assert again.status_code == 409 and again.json()["code"] == "already_at_warehouse"


def test_taking_back_a_lost_tool_closes_the_loss(custody):  # noqa: F811
    ctx = custody
    asset = held(ctx)
    report_lost(ctx, asset)
    assert recover(ctx, asset, "take_back").status_code == 200
    assert not AssetIncident.objects.filter(asset=asset, resolved_at__isnull=True).exists()
    assert holder(asset).holder_warehouse == ctx.world.warehouse


def test_a_lost_tool_found_with_someone_moves_to_them(custody):  # noqa: F811
    ctx = custody
    asset = held(ctx)
    assert (
        recover(ctx, asset, "found_with", membership_id=str(ctx.receiver_member.pk)).status_code
        == 409
    )
    report_lost(ctx, asset)
    response = recover(ctx, asset, "found_with", membership_id=str(ctx.receiver_member.pk))
    assert response.status_code == 200, response.content
    assert holder(asset).holder_membership == ctx.receiver_member
    assert not AssetIncident.objects.filter(asset=asset, resolved_at__isnull=True).exists()


def test_a_lost_tool_is_written_off_and_keeps_who_had_it(custody):  # noqa: F811
    ctx = custody
    asset = held(ctx)
    report_lost(ctx, asset)
    missing_reason = recover(ctx, asset, "write_off")
    assert missing_reason.status_code == 409 and missing_reason.json()["code"] == "reason_required"
    assert recover(ctx, asset, "write_off", note="Stolen from the job trailer").status_code == 200
    asset = ToolAsset.objects.get(pk=asset.pk)
    assert asset.lifecycle == "disposed"
    assert not CustodyPeriod.objects.filter(asset=asset, ends_at__isnull=True).exists()
    last = CustodyPeriod.objects.filter(asset=asset).order_by("-starts_at").first()
    assert last.holder_membership == ctx.world.member


def test_only_a_lost_tool_is_written_off(custody):  # noqa: F811
    ctx = custody
    asset = held(ctx)
    response = recover(ctx, asset, "write_off", note="Broken")
    assert response.status_code == 409 and response.json()["code"] == "asset_not_missing"
