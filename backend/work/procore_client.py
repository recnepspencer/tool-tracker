"""A small Procore REST client for the project sync.

Authentication is the OAuth client-credentials grant for a Developer Managed Service Account
(developers.procore.com/documentation/oauth-client-credentials). One token serves every company
that installed the app, and each request names its company in the Procore-Company-Id header,
which Procore requires on every call since it split into regions.

Error messages are shown to company admins, so they describe what to fix and never repeat the
credentials or Procore's response body.
"""

import json
import logging
import re
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 20
# Procore's documented maximum for List Projects v1.1; larger pages mean fewer rate-limited calls.
PROJECTS_PER_PAGE = 300
# A runaway guard: 300 pages is 90,000 projects, far beyond any one contractor.
MAX_PAGES = 300
# Renew a little early so a token never expires between pages.
TOKEN_MARGIN_SECONDS = 120
NEXT_LINK = re.compile(r'<([^>]+)>\s*;\s*rel="?next"?')


class ProcoreError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def configured():
    return bool(settings.PROCORE_CLIENT_ID and settings.PROCORE_CLIENT_SECRET)


def send(request):
    """Return (status, headers, body). The single seam tests replace."""
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, response.headers, response.read()
    except HTTPError as error:
        return error.code, error.headers, error.read()


def call(request):
    try:
        return send(request)
    except (URLError, TimeoutError, OSError) as error:
        # The URL and reason are safe to log; credentials travel in the body or headers.
        logger.warning("Procore request to %s failed: %s", request.full_url.split("?")[0], error)
        raise ProcoreError(
            "procore_unreachable", "Procore could not be reached. The next sync will try again."
        ) from error


def unavailable(status):
    return ProcoreError(
        "procore_unreachable",
        f"Procore is not answering normally (HTTP {status}). The next sync will try again.",
    )


_token_lock = threading.Lock()
_token = {"key": None, "value": "", "expires": 0.0}


def access_token():
    key = (settings.PROCORE_LOGIN_URL, settings.PROCORE_CLIENT_ID)
    with _token_lock:
        if _token["key"] == key and _token["expires"] > time.monotonic():
            return _token["value"]
        status, _, body = call(
            Request(
                f"{settings.PROCORE_LOGIN_URL}/oauth/token",
                data=urlencode(
                    {
                        "grant_type": "client_credentials",
                        "client_id": settings.PROCORE_CLIENT_ID,
                        "client_secret": settings.PROCORE_CLIENT_SECRET,
                    }
                ).encode(),
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "application/json",
                },
                method="POST",
            )
        )
        if status in (400, 401, 403):
            logger.warning("Procore rejected the client credentials (HTTP %s).", status)
            raise ProcoreError(
                "procore_credentials_rejected",
                "Procore rejected this server's Procore client ID or secret. "
                "Ask whoever runs Tool Tracker to check them.",
            )
        if status != 200:
            raise unavailable(status)
        try:
            payload = json.loads(body)
            value = payload["access_token"]
            lifetime = float(payload.get("expires_in") or 3600)
        except (ValueError, KeyError, TypeError) as error:
            raise unavailable(status) from error
        _token.update(
            key=key,
            value=value,
            expires=time.monotonic() + max(lifetime - TOKEN_MARGIN_SECONDS, 60),
        )
        return value


def forget_token():
    with _token_lock:
        _token.update(key=None, value="", expires=0.0)


def get_json(url, procore_company_id):
    request = Request(
        url,
        headers={
            "Authorization": f"Bearer {access_token()}",
            "Procore-Company-Id": str(procore_company_id),
            "Accept": "application/json",
        },
    )
    status, headers, body = call(request)
    if status == 401:
        # Procore answers 401 both for a stale token and for a company that never installed
        # the app. Drop the token so the next attempt starts fresh either way.
        forget_token()
    if status in (401, 403, 404):
        raise ProcoreError(
            "procore_company_access",
            f"Procore refused access to company {procore_company_id}. Check the company ID, "
            "and that a Procore company admin installed the Tool Tracker app there.",
        )
    if status != 200:
        raise unavailable(status)
    try:
        return json.loads(body), headers
    except ValueError as error:
        raise unavailable(status) from error


def active_projects(procore_company_id):
    """Every active project the app can see in the company, following Procore's pages."""
    query = urlencode(
        {
            "company_id": procore_company_id,
            "per_page": PROJECTS_PER_PAGE,
            "page": 1,
            "filters[by_status]": "Active",
        }
    )
    url = f"{settings.PROCORE_API_URL}/rest/v1.1/projects?{query}"
    projects = []
    for _ in range(MAX_PAGES):
        page, headers = get_json(url, procore_company_id)
        if not isinstance(page, list):
            raise unavailable(200)
        projects.extend(page)
        match = NEXT_LINK.search(headers.get("Link") or "") if headers else None
        if not match or not page:
            return projects
        url = match.group(1)
        # The next link carries the bearer token, so it must point back at Procore's API.
        if not url.startswith(f"{settings.PROCORE_API_URL}/"):
            raise unavailable(200)
    raise ProcoreError(
        "procore_too_many_projects", "Procore returned more projects than the sync can read."
    )
