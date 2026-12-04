"""Keeps a company's jobs in step with its active Procore projects.

Each active project the app can see becomes a job. A rename in Procore renames the job, a project
that closes or disappears archives its job (taking the crew off it, as a manual archive does),
and a project that becomes active again restores it. Jobs people made here have no Procore
project and are never touched.
"""

import logging

from backend_platform.api import conflict
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from companies.access import authorize_write, require_member
from companies.audit import record_company_event
from companies.models import Company
from companies.revisions import expect_revision

from . import procore_client
from .jobs import close_out
from .models import Job, ProcoreConnection
from .procore_client import ProcoreError

logger = logging.getLogger(__name__)
NAME_LIMIT = 200


class SyncBusy(Exception):
    """Another sync for the same company holds its lock."""


def connection_view(connection):
    return {
        "configured": procore_client.configured(),
        "procore_company_id": connection.procore_company_id,
        "revision": connection.revision,
        "last_attempt_at": connection.last_attempt_at,
        "last_synced_at": connection.last_synced_at,
        "last_error_code": connection.last_error_code,
        "last_error": connection.last_error,
        "project_count": connection.project_count,
        "created_count": connection.created_count,
        "renamed_count": connection.renamed_count,
        "archived_count": connection.archived_count,
        "restored_count": connection.restored_count,
    }


def read_connection(identity, company_id):
    require_member(identity, company_id, "company.manage")
    # Reading never creates the row; an unsaved default stands in until an admin saves.
    connection = ProcoreConnection.objects.filter(pk=company_id).first()
    return connection_view(connection or ProcoreConnection(company_id=company_id))


@transaction.atomic
def update_connection(identity, company_id, data):
    authorize_write(identity, company_id, "company.manage")
    ProcoreConnection.objects.get_or_create(company_id=company_id)
    connection = ProcoreConnection.objects.select_for_update().get(pk=company_id)
    expect_revision(connection, data.expected_revision)
    if data.procore_company_id != connection.procore_company_id:
        # Jobs from the old Procore company stay as ordinary jobs rather than being archived
        # because the new company doesn't list their projects.
        Job.objects.filter(company_id=company_id, procore_project_id__isnull=False).update(
            procore_project_id=None, revision=F("revision") + 1
        )
        connection.procore_company_id = data.procore_company_id
        connection.last_attempt_at = connection.last_synced_at = None
        connection.last_error_code = connection.last_error = ""
        connection.project_count = connection.created_count = connection.renamed_count = 0
        connection.archived_count = connection.restored_count = 0
    connection.revision += 1
    connection.save()
    record_company_event(
        identity,
        company_id,
        "work.procore_connection.updated",
        connection,
        metadata={"procore_company_id": connection.procore_company_id},
    )
    return connection_view(connection)


def sync_now(identity, company_id):
    """The admin's Sync now button. Procore failures are recorded, not raised."""
    require_member(identity, company_id, "company.manage")
    if not procore_client.configured():
        raise conflict("Procore isn't set up on this server yet.", code="procore_not_configured")
    try:
        connection = sync_company(company_id, identity)
    except SyncBusy as busy:
        raise conflict(
            "A Procore sync is already running. Try again in a minute.",
            code="procore_sync_running",
        ) from busy
    if connection is None:
        raise conflict("Enter your Procore company ID first.", code="procore_company_missing")
    return connection_view(connection)


def sync_all():
    """The scheduled sync: every company with a Procore company ID, one at a time."""
    if not procore_client.configured():
        return []
    results = []
    ids = ProcoreConnection.objects.filter(procore_company_id__isnull=False).values_list(
        "company_id", flat=True
    )
    for company_id in list(ids):
        try:
            connection = sync_company(company_id)
        except SyncBusy:
            # Someone pressed Sync now; that run covers this one.
            continue
        if connection is not None:
            results.append(connection)
    return results


@transaction.atomic
def sync_company(company_id, identity=None):
    """Sync one company. Returns its connection, or None when no Procore company is set.

    The connection row is the lock, held for the whole fetch and apply, so two syncs for one
    company never interleave; the second gives up at once instead of queueing behind the first.
    """
    connection = (
        ProcoreConnection.objects.select_for_update(skip_locked=True).filter(pk=company_id).first()
    )
    if connection is None:
        if ProcoreConnection.objects.filter(pk=company_id).exists():
            raise SyncBusy()
        return None
    if connection.procore_company_id is None:
        return None
    connection.last_attempt_at = timezone.now()
    try:
        projects = procore_client.active_projects(connection.procore_company_id)
        counts = apply_projects(company_id, connection.procore_company_id, projects, identity)
    except ProcoreError as error:
        logger.warning("Procore sync for company %s failed: %s", company_id, error.code)
        connection.last_error_code = error.code
        connection.last_error = error.message[:500]
        connection.save()
        return connection
    connection.last_synced_at = connection.last_attempt_at
    connection.last_error_code = connection.last_error = ""
    for key, value in counts.items():
        setattr(connection, f"{key}_count", value)
    connection.save()
    return connection


def apply_projects(company_id, procore_company_id, projects, identity):
    active = {}
    for project in projects:
        project_id = project.get("id") if isinstance(project, dict) else None
        name = " ".join(str(project.get("name") or "").split()) if project_id else ""
        # The list is already filtered to active projects; the flag is checked in case not.
        if isinstance(project_id, int) and name and project.get("active", True) is not False:
            active[project_id] = project
    # Serializes with job creation, which locks the company row before checking names.
    Company.objects.select_for_update().get(pk=company_id)
    synced = {
        job.procore_project_id: job
        for job in Job.objects.select_for_update()
        .filter(company_id=company_id, procore_project_id__isnull=False)
        .order_by("id")
    }
    running = [job for job in synced.values() if job.archived_at is None]
    if not active and running:
        # An empty answer is more likely a permissions change in Procore than every project
        # closing at once, and archiving would take every crew off its job.
        raise ProcoreError(
            "procore_no_projects",
            f"Procore listed no active projects for company {procore_company_id}, so no jobs "
            "were archived. Check which projects the Tool Tracker app can access in Procore.",
        )
    taken = {
        name.lower(): job_id
        for job_id, name in Job.objects.filter(company_id=company_id).values_list("id", "name")
    }
    counts = {"project": len(active), "created": 0, "renamed": 0, "archived": 0, "restored": 0}
    for project_id in sorted(active):
        project = active[project_id]
        job = synced.get(project_id)
        name = job_name(project, project_id, job.pk if job else None, taken)
        if job is None:
            job = Job.objects.create(
                company_id=company_id, name=name, procore_project_id=project_id
            )
            taken[name.lower()] = job.pk
            counts["created"] += 1
            record(identity, company_id, "work.job.created", job, project_id)
            continue
        renamed = job.name != name
        restored = job.archived_at is not None
        if not (renamed or restored):
            continue
        if renamed:
            taken.pop(job.name.lower(), None)
            taken[name.lower()] = job.pk
            job.name = name
            counts["renamed"] += 1
        if restored:
            job.archived_at = None
            counts["restored"] += 1
        job.revision += 1
        job.save()
        record(identity, company_id, "work.job.updated", job, project_id, archived=False)
    for project_id, job in synced.items():
        if project_id in active or job.archived_at is not None:
            continue
        job.archived_at = timezone.now()
        close_out(job, None, "Procore project closed")
        job.revision += 1
        job.save()
        counts["archived"] += 1
        record(identity, company_id, "work.job.updated", job, project_id, archived=True)
    return counts


def job_name(project, project_id, job_id, taken):
    """The project's name, unless another job already has it.

    Job names are unique in a company, so a clash falls back to Procore's display name (which
    usually adds the project number), then to the name with the Procore project ID.
    """
    base = " ".join(str(project.get("name")).split())[:NAME_LIMIT]
    display = " ".join(str(project.get("display_name") or "").split())[:NAME_LIMIT]
    suffix = f" (Procore {project_id})"
    candidates = [base, display, f"{base[: NAME_LIMIT - len(suffix)]}{suffix}"]
    for candidate in candidates:
        if candidate and taken.get(candidate.lower(), job_id) == job_id:
            return candidate
    return candidates[-1]


def record(identity, company_id, event_key, job, project_id, **metadata):
    record_company_event(
        identity,
        company_id,
        event_key,
        job,
        metadata={"source": "procore", "procore_project_id": project_id, **metadata},
    )
