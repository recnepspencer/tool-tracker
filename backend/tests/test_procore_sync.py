import json
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from threading import Event
from types import SimpleNamespace
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit

import pytest
from backend_platform.jobs import run_pending_jobs
from backend_platform.models import PlatformAuditEventRecord
from django.core.management import call_command
from django.db import close_old_connections, transaction
from django.utils import timezone

from companies.models import Company
from tests.conftest import login_client
from tests.factories import member_in
from tests.http_contract import assert_response
from work import procore, procore_client
from work.models import Job, JobAssignment, JobParticipationRequest, ProcoreConnection

API = "https://api.procore.test"
LOGIN = "https://login.procore.test"
PROCORE_COMPANY = 562949953421312  # Beyond 32 bits, as newer Procore regions issue.


class FakeProcore:
    """Answers the token and List Projects calls the way Procore's docs describe."""

    def __init__(self):
        self.projects = []
        self.per_page = None
        self.token_status = 200
        self.projects_status = 200
        self.unreachable = False
        self.requests = []

    def project(self, project_id, name, **fields):
        self.projects.append({"id": project_id, "name": name, "active": True, **fields})

    def rename(self, project_id, name):
        next(p for p in self.projects if p["id"] == project_id)["name"] = name

    def remove(self, project_id):
        self.projects = [p for p in self.projects if p["id"] != project_id]

    def __call__(self, request):
        self.requests.append(request)
        if self.unreachable:
            raise URLError("connection refused")
        url = urlsplit(request.full_url)
        if request.full_url == f"{LOGIN}/oauth/token":
            form = parse_qs(request.data.decode())
            assert form == {
                "grant_type": ["client_credentials"],
                "client_id": ["procore-client"],
                "client_secret": ["procore-secret"],
            }
            if self.token_status != 200:
                return self.token_status, {}, b'{"error":"invalid_client"}'
            return 200, {}, json.dumps({"access_token": "token-1", "expires_in": 5400}).encode()
        assert f"{url.scheme}://{url.netloc}{url.path}" == f"{API}/rest/v1.1/projects"
        assert request.get_header("Authorization") == "Bearer token-1"
        query = parse_qs(url.query)
        assert request.get_header("Procore-company-id") == query["company_id"][0]
        assert query["filters[by_status]"] == ["Active"]
        if self.projects_status != 200:
            return self.projects_status, {}, b'{"errors":"Forbidden"}'
        page = int(query["page"][0])
        size = self.per_page or int(query["per_page"][0])
        rows = [p for p in self.projects if p["active"]][(page - 1) * size : page * size]
        headers = {}
        if page * size < len([p for p in self.projects if p["active"]]):
            nxt = f"{API}/rest/v1.1/projects?company_id={query['company_id'][0]}&filters%5Bby_status%5D=Active&page={page + 1}&per_page={size}"
            headers["Link"] = f'<{nxt}>; rel="next", <{API}/x?page=1>; rel="first"'
        return 200, headers, json.dumps(rows).encode()

    def project_calls(self):
        return [r for r in self.requests if "/rest/" in r.full_url]


@pytest.fixture
def fake(settings, monkeypatch):
    settings.PROCORE_CLIENT_ID = "procore-client"
    settings.PROCORE_CLIENT_SECRET = "procore-secret"
    settings.PROCORE_API_URL = API
    settings.PROCORE_LOGIN_URL = LOGIN
    procore_client.forget_token()
    server = FakeProcore()
    monkeypatch.setattr(procore_client, "send", server)
    yield server
    procore_client.forget_token()


@pytest.fixture
def site(db, password_hash, fake):
    company = Company.objects.create(name="Procore contractor")
    admin = member_in(company, password_hash, "admin")
    manager = member_in(company, password_hash, "manager")
    worker = member_in(company, password_hash)
    ProcoreConnection.objects.create(company=company, procore_company_id=PROCORE_COMPANY)
    return SimpleNamespace(
        company=company,
        admin=admin,
        manager=manager,
        worker=worker,
        base=f"/api/companies/{company.pk}",
    )


def synced(company):
    return {
        job.procore_project_id: job
        for job in Job.objects.filter(company=company, procore_project_id__isnull=False)
    }


def run(site):
    (connection,) = procore.sync_all()
    assert connection.company_id == site.company.pk
    return connection


def test_sync_creates_renames_archives_and_restores(site, fake):
    fake.project(101, "Riverside Lighting")
    fake.project(102, "Airport Terminal B")
    connection = run(site)
    assert connection.last_error_code == "" and connection.last_synced_at is not None
    assert (connection.project_count, connection.created_count) == (2, 2)
    jobs = synced(site.company)
    assert {k: j.name for k, j in jobs.items()} == {
        101: "Riverside Lighting",
        102: "Airport Terminal B",
    }

    # A crew on the job and a pending request, to see archiving clear both.
    riverside = jobs[101]
    assignment = JobAssignment.objects.create(
        company=site.company,
        job=riverside,
        membership=site.worker.member,
        starts_at=timezone.now(),
        assigned_by=site.admin.member,
    )
    JobParticipationRequest.objects.create(
        company=site.company,
        job=jobs[102],
        membership=site.worker.member,
        intent="join",
        request_key="00000000-0000-0000-0000-000000000001",
        policy_revision=1,
    )

    fake.rename(102, "Airport Terminal B2")
    fake.remove(101)
    fake.projects.append({"id": 103, "name": "Closed job", "active": False})
    connection = run(site)
    assert (connection.renamed_count, connection.archived_count, connection.created_count) == (
        1,
        1,
        0,
    )
    jobs = synced(site.company)
    assert jobs[102].name == "Airport Terminal B2" and jobs[102].revision == 2
    assert jobs[101].archived_at is not None and 103 not in jobs
    assignment.refresh_from_db()
    assert assignment.ends_at is not None and assignment.ended_by is None
    assert assignment.end_reason == "Procore project closed"
    assert JobParticipationRequest.objects.get(job=jobs[102]).status == "pending"

    # Nothing changed in Procore, so nothing changes here.
    connection = run(site)
    assert (connection.renamed_count, connection.archived_count, connection.created_count) == (
        0,
        0,
        0,
    )
    assert synced(site.company)[102].revision == 2

    fake.project(101, "Riverside Lighting")
    fake.remove(102)
    connection = run(site)
    assert (connection.restored_count, connection.archived_count) == (1, 1)
    jobs = synced(site.company)
    assert jobs[101].archived_at is None
    assert JobParticipationRequest.objects.get(job=jobs[102]).status == "rejected"
    # Scheduled syncs are recorded with no person behind them.
    run_pending_jobs(limit=100)
    events = PlatformAuditEventRecord.objects.filter(event_key__startswith="work.job.")
    assert events.count() == 6
    assert all(not event.actor_user_id for event in events)


def test_hand_made_jobs_are_never_touched(site, fake):
    own = Job.objects.create(company=site.company, name="Riverside Lighting")
    archived = Job.objects.create(
        company=site.company, name="Shop cleanup", archived_at=timezone.now()
    )
    fake.project(101, "Riverside Lighting", display_name="24-001 - Riverside Lighting")
    fake.project(102, "Riverside lighting")
    fake.project(103, "Shop cleanup")
    run(site)
    jobs = synced(site.company)
    # Job names stay unique: clashes take Procore's display name, then the project ID.
    assert jobs[101].name == "24-001 - Riverside Lighting"
    assert jobs[102].name == "Riverside lighting (Procore 102)"
    assert jobs[103].name == "Shop cleanup (Procore 103)"
    fake.projects.clear()
    fake.project(999, "Something else")
    run(site)
    for job, revision in ((own, 1), (archived, 1)):
        before = job.archived_at
        job.refresh_from_db()
        assert job.revision == revision and job.archived_at == before
        assert job.procore_project_id is None
    assert own.archived_at is None


def test_sync_follows_every_page(site, fake):
    fake.per_page = 2
    for n in range(5):
        fake.project(200 + n, f"Project {n}")
    connection = run(site)
    assert connection.project_count == 5 and len(synced(site.company)) == 5
    calls = fake.project_calls()
    assert len(calls) == 3
    # One token covers every page.
    assert sum(1 for r in fake.requests if r.full_url.endswith("/oauth/token")) == 1
    first = parse_qs(urlsplit(calls[0].full_url).query)
    assert first["per_page"] == ["300"] and first["company_id"] == [str(PROCORE_COMPANY)]


@pytest.mark.parametrize(
    ("setup", "code"),
    [
        (lambda fake: setattr(fake, "token_status", 401), "procore_credentials_rejected"),
        (lambda fake: setattr(fake, "projects_status", 403), "procore_company_access"),
        (lambda fake: setattr(fake, "projects_status", 404), "procore_company_access"),
        (lambda fake: setattr(fake, "projects_status", 503), "procore_unreachable"),
        (lambda fake: setattr(fake, "unreachable", True), "procore_unreachable"),
        (lambda fake: fake.projects.clear(), "procore_no_projects"),
    ],
)
def test_failures_are_recorded_and_change_nothing(site, fake, setup, code, caplog):
    fake.project(101, "Riverside Lighting")
    first = run(site)
    setup(fake)
    procore_client.forget_token()
    connection = run(site)
    assert connection.last_error_code == code and connection.last_error
    assert connection.last_synced_at == first.last_synced_at
    assert connection.last_attempt_at > first.last_attempt_at
    job = synced(site.company)[101]
    assert job.archived_at is None and job.revision == 1
    assert "procore-secret" not in caplog.text and "token-1" not in caplog.text
    assert "procore-secret" not in connection.last_error


def test_admin_connects_syncs_and_reads_status(site, fake):
    ProcoreConnection.objects.all().delete()
    admin = login_client(site.admin.user)
    path = "/api/companies/{company_id}/procore"
    body = assert_response(admin.get(f"{site.base}/procore"), path, "get")
    assert body["configured"] is True and body["procore_company_id"] is None
    blocked = admin.post(f"{site.base}/procore/sync", content_type="application/json")
    assert blocked.status_code == 409 and blocked.json()["code"] == "procore_company_missing"

    body = assert_response(
        admin.post(
            f"{site.base}/procore",
            {"expected_revision": body["revision"], "procore_company_id": PROCORE_COMPANY},
            content_type="application/json",
        ),
        path,
    )
    assert body["procore_company_id"] == PROCORE_COMPANY
    fake.project(101, "Riverside Lighting")
    body = assert_response(
        admin.post(f"{site.base}/procore/sync", content_type="application/json"),
        "/api/companies/{company_id}/procore/sync",
    )
    assert body["created_count"] == 1 and body["last_error"] == ""
    run_pending_jobs(limit=100)
    event = PlatformAuditEventRecord.objects.get(event_key="work.job.created")
    assert event.actor_user_id == site.admin.user.pk

    jobs = assert_response(
        admin.get(f"{site.base}/jobs"), "/api/companies/{company_id}/jobs", "get"
    )
    assert jobs["items"][0]["procore_project_id"] == 101
    for secret in ("procore-secret", "procore-client"):
        assert secret not in admin.get(f"{site.base}/procore").content.decode()

    # Disconnecting turns synced jobs into ordinary ones rather than archiving them.
    body = admin.get(f"{site.base}/procore").json()
    admin.post(
        f"{site.base}/procore",
        {"expected_revision": body["revision"], "procore_company_id": None},
        content_type="application/json",
    )
    job = Job.objects.get(company=site.company)
    assert job.procore_project_id is None and job.archived_at is None


def test_only_admins_reach_the_connection(site):
    manager = login_client(site.manager.user)
    assert manager.get(f"{site.base}/procore").status_code == 403
    assert (
        manager.post(f"{site.base}/procore/sync", content_type="application/json").status_code
        == 403
    )
    assert (
        manager.post(
            f"{site.base}/procore",
            {"expected_revision": 1, "procore_company_id": 1},
            content_type="application/json",
        ).status_code
        == 403
    )


def test_sync_now_needs_server_credentials(site, settings):
    settings.PROCORE_CLIENT_SECRET = ""
    admin = login_client(site.admin.user)
    assert admin.get(f"{site.base}/procore").json()["configured"] is False
    response = admin.post(f"{site.base}/procore/sync", content_type="application/json")
    assert response.status_code == 409 and response.json()["code"] == "procore_not_configured"
    out = StringIO()
    call_command("sync_procore_projects", stdout=out)
    assert "not configured" in out.getvalue()


def test_procore_jobs_keep_name_and_status_but_take_crews(site, fake):
    fake.project(101, "Riverside Lighting")
    run(site)
    job = synced(site.company)[101]
    manager = login_client(site.manager.user)
    url = f"{site.base}/jobs/{job.pk}"
    for change in ({"name": "Renamed"}, {"name": job.name, "archived": True}):
        response = manager.post(
            f"{url}/update",
            {"expected_revision": job.revision, **change},
            content_type="application/json",
        )
        assert response.status_code == 409
        assert response.json()["code"] == "job_managed_by_procore"
    staffed = manager.post(
        f"{url}/members",
        {"expected_revision": job.revision, "membership_ids": [str(site.worker.member.pk)]},
        content_type="application/json",
    )
    assert staffed.status_code == 200, staffed.content
    assert len(staffed.json()["assignments"]) == 1


def test_scheduled_command_reports_codes_only(site, fake):
    fake.projects_status = 403
    out = StringIO()
    call_command("sync_procore_projects", stdout=out)
    assert f"{site.company.pk}: procore_company_access" in out.getvalue()
    assert str(PROCORE_COMPANY) not in out.getvalue()


@pytest.mark.django_db(transaction=True)
def test_a_second_sync_gives_up_while_one_runs(password_hash, fake):
    company = Company.objects.create(name="Concurrent")
    ProcoreConnection.objects.create(company=company, procore_company_id=7)
    fake.project(101, "Riverside Lighting")
    holding, release = Event(), Event()

    def hold():
        close_old_connections()
        try:
            with transaction.atomic():
                ProcoreConnection.objects.select_for_update().get(pk=company.pk)
                holding.set()
                release.wait(timeout=10)
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(hold)
        assert holding.wait(timeout=10)
        try:
            with pytest.raises(procore.SyncBusy):
                procore.sync_company(company.pk)
            assert procore.sync_all() == []
        finally:
            release.set()
        future.result()
    assert procore.sync_company(company.pk).created_count == 1
