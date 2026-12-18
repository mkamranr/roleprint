from __future__ import annotations

import os
import tempfile
from pathlib import Path

# Configure an isolated database and storage before the app is imported.
_TMP = Path(tempfile.mkdtemp(prefix="roleprint-test-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["STORAGE_ROOT"] = str(_TMP / "data")
os.environ["APP_ENV"] = "test"
os.environ["SMTP_HOST"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402,F401
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import rate_limiter  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.templates.service import sync_templates  # noqa: E402

PASSWORD = "Sup3r-secret-pass"


Base.metadata.create_all(engine)


@pytest.fixture(autouse=True)
def _db():
    # Clearing rows in one transaction is much faster than recreating the schema per test.
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
    with SessionLocal() as db:
        sync_templates(db)
    rate_limiter.reset()
    yield


class ApiClient(TestClient):
    """TestClient that automatically sends the CSRF header after sign-in."""

    csrf: str = ""

    def request(self, method, url, *args, **kwargs):  # type: ignore[override]
        headers = dict(kwargs.pop("headers", None) or {})
        if self.csrf and "X-CSRF-Token" not in headers:
            headers["X-CSRF-Token"] = self.csrf
        resp = super().request(method, url, *args, headers=headers, **kwargs)
        if resp.headers.get("content-type", "").startswith("application/json"):
            try:
                body = resp.json()
                if isinstance(body, dict) and body.get("csrf_token"):
                    self.csrf = body["csrf_token"]
            except ValueError:
                pass
        return resp


def make_client(email: str = "alex@example.com", name: str = "Alex Johnson") -> ApiClient:
    c = ApiClient(app)
    r = c.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD, "full_name": name})
    assert r.status_code == 201, r.text
    return c


@pytest.fixture
def client() -> ApiClient:
    return make_client()


@pytest.fixture
def other_client() -> ApiClient:
    return make_client("mallory@example.com", "Mallory Other")


def seed_profile(c: ApiClient) -> dict:
    c.patch("/api/v1/profile", json={
        "full_name": "Alex Johnson", "headline": "Senior AI Engineer", "email": "alex@example.com",
        "phone": "+971 50 123 4567", "location": "Abu Dhabi", "linkedin": "linkedin.com/in/alex",
        "summary": "Senior AI Engineer with over 15 years of experience building scalable AI solutions and ML systems.",
    })
    exp = c.post("/api/v1/profile/experiences", json={
        "title": "Senior AI Engineer", "employer": "Alpha Data", "start_date": "2019-01", "is_current": True,
        "technologies": ["Python"], "bullets": [
            {"text": "Lead AI projects for enterprise solutions."},
            {"text": "Designed scalable ML pipelines.", "metric": "40+ models"},
            {"text": "Mentored junior developers."},
        ],
    }).json()
    c.post("/api/v1/profile/education", json={"institution": "University of Wolverhampton", "qualification": "MSc",
                                              "field_of_study": "Computer Science", "start_date": "2019", "end_date": "2021"})
    for s in ["Python", "Machine Learning", "Deep Learning", "MLOps", "AWS"]:
        c.post("/api/v1/profile/skills", json={"name": s, "category": "AI"})
    c.post("/api/v1/profile/projects", json={"name": "SecureFix", "description": "Vulnerability triage."})
    return exp
