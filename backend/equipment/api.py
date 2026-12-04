from datetime import date, datetime
from typing import Literal
from uuid import UUID

from backend_platform.api import define_http_endpoint
from cleanforce_identity.users.facade import current_identity
from django.http import HttpRequest
from django.views.decorators.csrf import csrf_protect
from ninja import Query, Router, Schema, Status
from pydantic import ConfigDict, Field

from .queries import list_assets, read_request
from .request_tool import request_tool

router = Router(tags=["tools"])


class AssetView(Schema):
    id: UUID
    serial_number: str | None
    unit_code: str | None
    requires_unit_code: bool
    acquisition_date: date | None
    acquisition_cost: str | None
    notes: str
    tool_model_id: UUID
    category_id: UUID
    category_name: str
    custody_started_at: datetime | None
    name: str
    manufacturer: str
    model_number: str
    lifecycle: Literal["active", "retired", "disposed"]
    serviceability: Literal["serviceable", "damaged", "out_of_service"]
    missing: bool
    warehouse_id: UUID | None
    requestable: bool
    unavailable_reason: str | None
    revision: int
    holder_membership_id: UUID | None
    holder_name: str | None
    holder_access_state: Literal["active", "suspended", "disabled"] | None
    holder_ended_at: datetime | None
    warehouse_name: str | None
    origin_warehouse_id: UUID
    origin_warehouse_name: str
    responsible_warehouse_id: UUID
    responsible_warehouse_name: str
    pending_handoff_id: UUID | None
    requested_by_name: str | None
    # Where in the home warehouse it is kept.
    storage_location: str
    # When the person holding it said they'd bring it back, and whether that has passed.
    due_on: date | None
    overdue: bool
    pending_extension_until: date | None
    registration_photo_id: UUID | None


class AssetPage(Schema):
    items: list[AssetView]
    next_offset: int | None


class PageInput(Schema):
    # Crews load whole inventories over high-latency links; large pages mean fewer round trips.
    limit: int = Field(default=50, ge=1, le=500)
    offset: int = Field(default=0, ge=0)


class RequestInput(Schema):
    model_config = ConfigDict(extra="forbid")
    request_key: UUID
    note: str = Field(default="", max_length=2000)
    # A tool special enough to carry a required code is asked for by that code.
    unit_code: str | None = Field(default=None, max_length=12)
    # When the requester expects to bring it back; the app asks for it on every checkout.
    expected_return_on: date | None = None


class RequestView(Schema):
    id: UUID
    asset_id: UUID
    requester_id: UUID
    source_custody_id: UUID
    status: Literal["pending", "approved", "rejected", "withdrawn", "fulfilled"]
    note: str
    expected_return_on: date | None
    requested_at: datetime
    revision: int
    decided_at: datetime | None
    decision_note: str
    source_warehouse_id: UUID | None
    requester_name: str
    requester_eligible: bool
    # The requester named this unit by its code; approving hands it over.
    requires_unit_code: bool

    @staticmethod
    def resolve_requires_unit_code(obj):
        return obj.asset.tool_model.requires_unit_code

    @staticmethod
    def resolve_source_warehouse_id(obj):
        return obj.source_custody.holder_warehouse_id

    @staticmethod
    def resolve_requester_name(obj):
        return obj.requester.person.preferred_name

    @staticmethod
    def resolve_requester_eligible(obj):
        from companies.access import capabilities

        return (
            obj.requester.access_state == "active"
            and obj.requester.ended_at is None
            and "tools.transfer" in capabilities(obj.requester)
        )


def browse_tools(
    request: HttpRequest,
    company_id: UUID,
    page: Query[PageInput],
    search: str = "",
    warehouse_id: UUID | None = None,
    holder_membership_id: UUID | None = None,
    unit_code: str = "",
):
    return list_assets(
        current_identity(request),
        company_id,
        limit=page.limit,
        offset=page.offset,
        search=search,
        warehouse_id=warehouse_id,
        holder_membership_id=holder_membership_id,
        unit_code=unit_code,
    )


@csrf_protect
def create_request(request: HttpRequest, company_id: UUID, asset_id: UUID, data: RequestInput):
    result, created = request_tool(
        identity=current_identity(request),
        company_id=company_id,
        asset_id=asset_id,
        request_key=data.request_key,
        note=data.note,
        unit_code=data.unit_code,
        expected_return_on=data.expected_return_on,
    )
    return Status(201 if created else 200, RequestView.model_validate(result))


def get_request(request: HttpRequest, company_id: UUID, request_id: UUID):
    return RequestView.model_validate(
        read_request(current_identity(request), company_id, request_id)
    )


define_http_endpoint(
    router,
    method="get",
    path="/companies/{company_id}/tools",
    endpoint=browse_tools,
    response=AssetPage,
)
define_http_endpoint(
    router,
    method="post",
    path="/companies/{company_id}/tools/{asset_id}/requests",
    endpoint=create_request,
    response={201: RequestView, 200: RequestView},
)
define_http_endpoint(
    router,
    method="get",
    path="/companies/{company_id}/tool-requests/{request_id}",
    endpoint=get_request,
    response=RequestView,
)
