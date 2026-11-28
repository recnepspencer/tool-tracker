from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4

import pytest
from PIL import Image

from equipment.models import CustodyHandoff, CustodyPeriod, ToolAsset
from tests.conftest import login_client
from tests.factories import member_in
from tests.http_contract import assert_response

JSON = "application/json"


@pytest.fixture
def coded(world, password_hash, api_client):
    manager = member_in(world.company, password_hash, "manager")
    world.model.requires_unit_code = True
    world.model.save()
    for asset, code in zip(world.assets, ["F8NE", "K2PM"], strict=True):
        asset.unit_code = code
        asset.save()
    return SimpleNamespace(
        world=world,
        worker=api_client,
        manager=login_client(manager.user),
        base=f"/api/companies/{world.company.pk}",
    )


def offer(ctx, asset):
    response = ctx.manager.post(
        f"{ctx.base}/tools/{asset.pk}/handoffs",
        {
            "request_key": str(uuid4()),
            "expected_revision": asset.revision,
            "destination_membership_id": str(ctx.world.member.pk),
        },
        content_type=JSON,
    )
    body = assert_response(
        response, "/api/companies/{company_id}/tools/{asset_id}/handoffs", status=201
    )
    assert body["requires_unit_code"] is True
    return CustodyHandoff.objects.get(pk=body["id"])


def accept(ctx, handoff, **proof):
    return ctx.worker.post(
        f"{ctx.base}/handoffs/{handoff.pk}/accept",
        {"expected_revision": handoff.revision, **proof},
        content_type=JSON,
    )


def held_by_worker(ctx, asset):
    return CustodyPeriod.objects.filter(
        asset=asset, ends_at__isnull=True, holder_membership=ctx.world.member
    ).exists()


def test_a_coded_tool_is_accepted_only_with_its_own_code(coded):
    ctx = coded
    asset = ctx.world.assets[0]
    handoff = offer(ctx, asset)

    missing = accept(ctx, handoff)
    assert missing.status_code == 409
    assert missing.json()["code"] == "unit_code_required"

    swapped = accept(ctx, handoff, unit_code="K2PM")
    assert swapped.status_code == 409
    assert swapped.json()["code"] == "unit_code_mismatch"
    assert not held_by_worker(ctx, asset)

    accepted = assert_response(
        accept(ctx, handoff, unit_code=" f8ne "),
        "/api/companies/{company_id}/handoffs/{handoff_id}/{action}",
    )
    assert accepted["receipt_verification"] == "code"
    assert accepted["receipt_photo_id"] is None
    assert held_by_worker(ctx, asset)


def test_a_photo_stands_in_for_an_unreadable_label_and_is_recorded(coded):
    ctx = coded
    asset = ctx.world.assets[0]
    handoff = offer(ctx, asset)
    image = BytesIO()
    Image.new("RGB", (8, 8), "white").save(image, format="PNG")
    image.seek(0)
    image.name = "label.png"
    upload = ctx.worker.post(f"{ctx.base}/files", {"purpose": "handoff", "file": image})
    assert upload.status_code == 200, upload.content

    accepted = assert_response(
        accept(ctx, handoff, photo_id=upload.json()["id"]),
        "/api/companies/{company_id}/handoffs/{handoff_id}/{action}",
    )
    assert accepted["receipt_verification"] == "photo"
    assert accepted["receipt_photo_id"] == upload.json()["id"]
    assert held_by_worker(ctx, asset)


def test_declining_a_coded_tool_needs_no_code(coded):
    ctx = coded
    handoff = offer(ctx, ctx.world.assets[0])
    response = ctx.worker.post(
        f"{ctx.base}/handoffs/{handoff.pk}/decline",
        {"expected_revision": handoff.revision, "note": "Wrong drill"},
        content_type=JSON,
    )
    assert response.status_code == 200, response.content
    assert response.json()["receipt_verification"] == ""


def test_the_receiver_cannot_read_the_code_until_they_hold_the_tool(coded):
    ctx = coded
    asset = ctx.world.assets[0]
    handoff = offer(ctx, asset)
    detail = f"{ctx.base}/tools/{asset.pk}"

    before = ctx.worker.get(detail).json()
    assert before["unit_code"] is None
    assert before["requires_unit_code"] is True
    assert ctx.manager.get(detail).json()["unit_code"] == "F8NE"

    assert accept(ctx, handoff, unit_code="F8NE").status_code == 200
    assert ctx.worker.get(detail).json()["unit_code"] == "F8NE"


def test_anyone_can_look_a_tool_up_by_the_code_on_its_label(coded):
    ctx = coded
    found = ctx.worker.get(f"{ctx.base}/tools", {"unit_code": "k2pm"}).json()["items"]
    assert [item["id"] for item in found] == [str(ctx.world.assets[1].pk)]
    assert ctx.worker.get(f"{ctx.base}/tools", {"unit_code": "ZZZZ"}).json()["items"] == []


def test_registration_generates_a_code_or_keeps_the_one_typed(coded):
    ctx = coded
    body = {
        "tool_model_id": str(ctx.world.model.pk),
        "warehouse_id": str(ctx.world.warehouse.pk),
    }
    generated = assert_response(
        ctx.manager.post(
            f"{ctx.base}/tools", {**body, "request_key": str(uuid4())}, content_type=JSON
        ),
        "/api/companies/{company_id}/tools",
        status=201,
    )
    assert len(generated["unit_code"]) == 4
    assert generated["unit_code"] not in {"F8NE", "K2PM"}

    typed = ctx.manager.post(
        f"{ctx.base}/tools",
        {**body, "request_key": str(uuid4()), "unit_code": "ne-0042"},
        content_type=JSON,
    )
    assert typed.status_code == 201, typed.content
    assert typed.json()["unit_code"] == "NE-0042"

    duplicate = ctx.manager.post(
        f"{ctx.base}/tools",
        {**body, "request_key": str(uuid4()), "unit_code": "F8NE"},
        content_type=JSON,
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "unit_code_taken"

    malformed = ctx.manager.post(
        f"{ctx.base}/tools",
        {**body, "request_key": str(uuid4()), "unit_code": "no spaces"},
        content_type=JSON,
    )
    assert malformed.status_code == 400


def test_editing_a_tool_changes_its_code_but_cannot_remove_a_required_one(coded):
    ctx = coded
    asset = ctx.world.assets[0]
    url = f"{ctx.base}/tools/{asset.pk}/update"

    changed = ctx.manager.post(
        url, {"expected_revision": asset.revision, "unit_code": "D100"}, content_type=JSON
    )
    assert changed.status_code == 200, changed.content
    assert changed.json()["unit_code"] == "D100"

    kept = ctx.manager.post(
        url,
        {"expected_revision": changed.json()["revision"], "unit_code": None},
        content_type=JSON,
    )
    assert kept.status_code == 200, kept.content
    assert kept.json()["unit_code"] == "D100"

    taken = ctx.manager.post(
        url,
        {"expected_revision": kept.json()["revision"], "unit_code": "K2PM"},
        content_type=JSON,
    )
    assert taken.status_code == 409
    assert taken.json()["code"] == "unit_code_taken"


def test_turning_codes_on_for_a_model_labels_its_existing_units(world, password_hash):
    manager = login_client(member_in(world.company, password_hash, "manager").user)
    base = f"/api/companies/{world.company.pk}"
    assert all(asset.unit_code is None for asset in world.assets)

    response = manager.post(
        f"{base}/tool-models/{world.model.pk}/update",
        {
            "expected_revision": world.model.revision,
            "category_id": str(world.model.category_id),
            "name": world.model.name,
            "manufacturer": world.model.manufacturer,
            "model_number": world.model.model_number,
            "requires_unit_code": True,
        },
        content_type=JSON,
    )
    assert response.status_code == 200, response.content
    assert response.json()["requires_unit_code"] is True
    codes = list(
        ToolAsset.objects.filter(tool_model=world.model).values_list("unit_code", flat=True)
    )
    assert len(set(codes)) == 2
    assert all(code and len(code) == 4 for code in codes)


def test_uncoded_tools_are_accepted_as_before(world, password_hash, api_client):
    manager = login_client(member_in(world.company, password_hash, "manager").user)
    base = f"/api/companies/{world.company.pk}"
    asset = world.assets[0]
    proposed = manager.post(
        f"{base}/tools/{asset.pk}/handoffs",
        {
            "request_key": str(uuid4()),
            "expected_revision": asset.revision,
            "destination_membership_id": str(world.member.pk),
        },
        content_type=JSON,
    )
    assert proposed.status_code == 201, proposed.content
    assert proposed.json()["requires_unit_code"] is False
    accepted = api_client.post(
        f"{base}/handoffs/{proposed.json()['id']}/accept",
        {"expected_revision": 1},
        content_type=JSON,
    )
    assert accepted.status_code == 200, accepted.content
    assert accepted.json()["receipt_verification"] == ""
