"""Unit codes: the company's own name for one physical tool.

Every tool has one. Only models that require it have the receiver confirm it.
"""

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


def generate_unit_code(company_id):
    for _ in range(64):
        code = "".join(secrets.choice(ALPHABET) for _ in range(GENERATED_LENGTH))
        if not ToolAsset.objects.filter(company_id=company_id, unit_code=code).exists():
            return code
    raise conflict("No unit code is free. Enter one by hand.", code="unit_codes_exhausted")


def claim_unit_code(company_id, requested, *, asset_id=None):
    """Return the requested code if no other tool has it, or a new one when none is requested."""
    lock_unit_codes(company_id)
    if not requested:
        return generate_unit_code(company_id)
    if (
        ToolAsset.objects.filter(company_id=company_id, unit_code=requested)
        .exclude(pk=asset_id)
        .exists()
    ):
        raise conflict("Another tool already uses this code.", code="unit_code_taken")
    return requested


def verify_receipt(member, asset, data):
    """Return how the receiver proved the unit, and the photo when that was the proof."""
    if not asset.tool_model.requires_unit_code:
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
