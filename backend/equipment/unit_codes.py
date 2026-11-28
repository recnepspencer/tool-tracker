"""Unit codes: the company's own label for one physical tool, confirmed on receipt."""

import re
import secrets

from backend_platform.api import conflict
from django.db import connection

from evidence.files import claim_file

from .models import ToolAsset

# No 0/O or 1/I/L: the code is read off a worn label and typed on a phone.
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
GENERATED_LENGTH = 4
PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9-]{1,11}$")


def normalize_unit_code(value):
    """Return the stored form of a typed or scanned code, or None when it is blank."""
    text = (value or "").strip().upper()
    if not text:
        return None
    if not PATTERN.fullmatch(text):
        raise ValueError("Use 2 to 12 letters, digits, or hyphens.")
    return text


def lock_unit_codes(company_id):
    """Serialize code assignment for one company; taken after every row lock."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [str(company_id)])


def generate_unit_code(company_id, taken=()):
    used = set(taken)
    for _ in range(64):
        code = "".join(secrets.choice(ALPHABET) for _ in range(GENERATED_LENGTH))
        if (
            code not in used
            and not ToolAsset.objects.filter(company_id=company_id, unit_code=code).exists()
        ):
            return code
    raise conflict("No unit code is free. Enter one by hand.", code="unit_codes_exhausted")


def set_unit_code(asset, requested, *, required):
    """Apply a requested code to a locked asset, generating one when the model needs it."""
    lock_unit_codes(asset.company_id)
    code = requested or (asset.unit_code if required else None)
    if code is None and required:
        code = generate_unit_code(asset.company_id)
    if (
        code
        and ToolAsset.objects.filter(company_id=asset.company_id, unit_code=code)
        .exclude(pk=asset.pk)
        .exists()
    ):
        raise conflict("Another tool already uses this code.", code="unit_code_taken")
    asset.unit_code = code


def assign_missing_codes(model):
    """Give every uncoded unit of a newly coded model its own code."""
    lock_unit_codes(model.company_id)
    assets = list(
        ToolAsset.objects.select_for_update().filter(tool_model=model, unit_code__isnull=True)
    )
    taken = []
    for asset in assets:
        asset.unit_code = generate_unit_code(model.company_id, taken)
        taken.append(asset.unit_code)
        asset.revision += 1
    ToolAsset.objects.bulk_update(assets, ["unit_code", "revision"])
    return len(assets)


def receipt_requires_code(asset):
    return bool(asset.tool_model.requires_unit_code and asset.unit_code)


def verify_receipt(member, asset, data):
    """Return how the receiver proved the unit, and the photo when that was the proof."""
    if not receipt_requires_code(asset):
        return "", None
    if data.unit_code:
        if data.unit_code != asset.unit_code:
            raise conflict(
                "That code belongs to a different tool. Check the label and try again.",
                code="unit_code_mismatch",
            )
        return "code", None
    if data.photo_id:
        return "photo", claim_file(member, data.photo_id, "handoff")
    raise conflict(
        "Scan or enter the code on this tool, or attach a photo that shows it.",
        code="unit_code_required",
    )
