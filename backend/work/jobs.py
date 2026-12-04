from backend_platform.api import conflict
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from companies.access import authorize_write
from companies.audit import record_company_event
from companies.models import Company
from companies.revisions import expect_revision

from .models import Job, JobAssignment, JobParticipationRequest
from .participation import lock_job


def reject_duplicate_name(company_id, name, exclude=None):
    # The name is how people tell jobs apart, so two can't share one.
    if (
        Job.objects.filter(company_id=company_id, name__iexact=name.strip())
        .exclude(pk=exclude)
        .exists()
    ):
        raise conflict("Another job already has this name.", code="job_name_exists")


def close_out(job, actor, note):
    """Archiving a job takes everyone off it and turns down what is still waiting.

    actor is None when the Procore sync archives the job.
    """
    now = timezone.now()
    JobAssignment.objects.filter(job=job, ends_at__isnull=True).update(
        ends_at=now, ended_by=actor, end_reason=note
    )
    JobParticipationRequest.objects.filter(job=job, status="pending").update(
        status="rejected",
        decided_at=now,
        decided_by=actor,
        decision_note=note,
        revision=F("revision") + 1,
    )


@transaction.atomic
def create_job(identity, company_id, data):
    authorize_write(identity, company_id, "jobs.manage")
    Company.objects.select_for_update().get(pk=company_id)
    reject_duplicate_name(company_id, data.name)
    result = Job.objects.create(company_id=company_id, name=data.name)
    record_company_event(identity, company_id, "work.job.created", result)
    return result


@transaction.atomic
def update_job(identity, company_id, job_id, data):
    actor = authorize_write(identity, company_id, "jobs.manage")
    job = lock_job(company_id, job_id)
    expect_revision(job, data.expected_revision)
    # Procore owns a synced job's name and whether it is running; the next sync would undo
    # an edit made here.
    if job.procore_project_id is not None and (
        data.name != job.name or data.archived != (job.archived_at is not None)
    ):
        raise conflict(
            "This job comes from Procore. Change its name or status in Procore.",
            code="job_managed_by_procore",
        )
    reject_duplicate_name(company_id, data.name, exclude=job.pk)
    job.name = data.name
    archiving = data.archived and job.archived_at is None
    job.archived_at = (job.archived_at or timezone.now()) if data.archived else None
    if archiving:
        close_out(job, actor, "Job archived")
    job.revision += 1
    job.save()
    record_company_event(
        identity,
        company_id,
        "work.job.updated",
        job,
        metadata={"archived": data.archived},
    )
    return job
