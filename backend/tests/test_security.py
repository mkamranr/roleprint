"""Tenant isolation across every ID-bearing route, plus baseline security controls."""
from __future__ import annotations

import re

import pytest

from app.main import app
from tests.conftest import make_client, seed_profile
from tests.test_jobmatch import JD

RESUME_TXT = b"""Alex Johnson
alex@example.com | +971 50 123 4567

EXPERIENCE
Senior AI Engineer, Alpha Data
Jan 2019 - Present
- Designed scalable ML pipelines.

SKILLS
Python, AWS
"""

# Routes whose path parameter is not an owned resource (public catalogue or action names covered elsewhere).
SKIP = {"/api/v1/countries/{code}", "/api/v1/ai/preview/{action}", "/api/v1/ai/actions/{action}"}


def _owner_world(c) -> dict[str, str]:
    """Create one of every owned resource and return path-parameter values pointing at them."""
    seed_profile(c)
    ids: dict[str, str] = {}
    prof = c.get("/api/v1/profile").json()
    for kind in ("experiences", "education", "projects", "skills"):
        ids[f"entry:{kind}"] = prof[kind][0]["id"]
    for kind, body in {"certifications": {"name": "AWS SA"}, "languages": {"name": "Arabic"},
                       "awards": {"title": "Best paper"}, "publications": {"title": "On MLOps"},
                       "volunteering": {"role": "Mentor", "organization": "Code Club"}}.items():
        r = c.post(f"/api/v1/profile/{kind}", json=body)
        assert r.status_code == 201, (kind, r.text)
        ids[f"entry:{kind}"] = r.json()["id"]
    r = c.post("/api/v1/resumes", json={"title": "Owner resume"}).json()
    ids["resume_id"] = r["id"]
    ids["version_id"] = c.get(f"/api/v1/resumes/{r['id']}/versions").json()[0]["id"]
    ex = c.post(f"/api/v1/resumes/{r['id']}/export", json={"format": "pdf"})
    assert ex.status_code == 201, ex.text
    ids["export_id"] = ex.json()["id"]
    app_ = c.post("/api/v1/applications", json={"company": "Acme", "role": "ML Engineer", "job_description": JD,
                                                "resume_id": r["id"]}).json()
    ids["app_id"] = app_["id"]
    ids["analysis_id"] = c.post("/api/v1/job-match/analyze", json={"application_id": app_["id"]}).json()["id"]
    ids["letter_id"] = c.post("/api/v1/cover-letters", json={"application_id": app_["id"]}).json()["id"]
    imp = c.post("/api/v1/imports", files={"file": ("cv.txt", RESUME_TXT, "text/plain")})
    assert imp.status_code in (200, 201), imp.text
    ids["import_id"] = imp.json()["id"]
    ids["fmt"] = "pdf"
    return ids


def _snapshot(c, ids) -> dict:
    return {
        "profile": c.get("/api/v1/profile").json(),
        "resume": c.get(f"/api/v1/resumes/{ids['resume_id']}").json(),
        "versions": c.get(f"/api/v1/resumes/{ids['resume_id']}/versions").json(),
        "applications": c.get("/api/v1/applications").json(),
        "letter": c.get(f"/api/v1/cover-letters/{ids['letter_id']}").json(),
        "analysis": c.get(f"/api/v1/job-match/{ids['analysis_id']}").json(),
        "import": c.get(f"/api/v1/imports/{ids['import_id']}").json(),
        "exports": c.get(f"/api/v1/resumes/{ids['resume_id']}/exports").json(),
    }


def _fill(path: str, ids: dict[str, str]) -> str:
    m = re.match(r"/api/v1/profile/(\w+)/\{entry_id\}", path)
    if m:
        return path.replace("{entry_id}", ids[f"entry:{m.group(1)}"])
    return re.sub(r"\{(\w+)\}", lambda x: ids[x.group(1)], path)


def test_no_route_exposes_or_changes_another_users_data(client):
    ids = _owner_world(client)
    ids["provider_id"] = "00000000-0000-0000-0000-000000000000"  # AI routes covered in test_ai
    before = _snapshot(client, ids)
    attacker = make_client("mallory@example.com", "Mallory")
    checked = 0
    for path, ops in app.openapi()["paths"].items():
        if "{" not in path or path in SKIP:
            continue
        url = _fill(path, ids)
        if path.endswith("/versions/compare"):
            url += f"?a={ids['version_id']}&b={ids['version_id']}"
        for method in ops:
            # Generic bodies: either rejected by validation or by ownership — never a success.
            body = {"lock_version": 1, "title": "pwned", "format": "pdf", "mode": "merge", "profile": {},
                    "change_summary": "x", "status": "offer", "accepted_suggestion_ids": [], "content": None}
            kwargs = {} if method == "get" or method == "delete" else {"json": body}
            r = attacker.request(method.upper(), url, **kwargs)
            checked += 1
            assert r.status_code < 200 or r.status_code >= 300, f"{method.upper()} {path} -> {r.status_code}"
            if method == "get":
                expected = 403 if path.startswith("/api/v1/admin") else 404
                assert r.status_code == expected, f"GET {path} -> {r.status_code}"
            # Responses never echo the owner's content.
            assert "Alpha Data" not in r.text and "alex@example.com" not in r.text, f"{method} {path} leaks data"
    assert checked >= 50
    assert _snapshot(client, ids) == before


def test_unauthenticated_and_csrf(client):
    anon = make_client.__globals__["ApiClient"](app)
    for path in ("/api/v1/profile", "/api/v1/resumes", "/api/v1/applications", "/api/v1/cover-letters",
                 "/api/v1/ai/status", "/api/v1/admin/diagnostics"):
        assert anon.get(path).status_code == 401, path
    # A signed-in session without the CSRF header cannot change anything.
    r = client.post("/api/v1/resumes", json={"title": "x"}, headers={"X-CSRF-Token": "wrong"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_failed"


def test_security_headers_and_no_store(client):
    r = client.get("/api/v1/me")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["x-request-id"]
    cookie = client.cookies.jar
    session = next(c for c in cookie if c.name == "rp_session")
    assert session.has_nonstandard_attr("HttpOnly") or session._rest.get("HttpOnly") is not None


@pytest.mark.parametrize("path", ["/api/v1/admin/diagnostics", "/api/v1/admin/audit-logs", "/api/v1/admin/ai/policy"])
def test_admin_routes_require_admin(client, path):
    assert client.get(path).status_code == 403
