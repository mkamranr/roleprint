"""Operational endpoints: metrics, privacy-preserving analytics, health."""
from __future__ import annotations

import json

from app.core import metrics
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.modules.analytics.models import UsageCounter
from app.modules.identity.models import User
from tests.conftest import seed_profile


def test_metrics_require_a_configured_token(client, monkeypatch):
    assert client.get("/metrics").status_code == 404  # disabled by default
    monkeypatch.setattr(get_settings(), "metrics_token", "s3cret-token")
    assert client.get("/metrics", headers={"Authorization": "Bearer wrong"}).status_code == 404
    metrics.reset()
    client.get("/api/v1/resumes")
    body = client.get("/metrics", headers={"Authorization": "Bearer s3cret-token"}).text
    assert "roleprint_up 1" in body
    # route templates, never raw ids or query strings
    assert 'route="/api/v1/resumes",status="2xx"' in body
    assert "roleprint_http_request_duration_seconds_bucket" in body


def test_analytics_are_anonymous_daily_counts(client, monkeypatch):
    seed_profile(client)
    r = client.post("/api/v1/resumes", json={"title": "One"}).json()
    client.post("/api/v1/resumes", json={"title": "Two"})
    client.post(f"/api/v1/resumes/{r['id']}/export", json={"format": "pdf"})
    with SessionLocal() as db:
        rows = db.query(UsageCounter).all()
        totals = {}
        for x in rows:
            totals[x.event] = totals.get(x.event, 0) + x.count
        assert totals["resume.created"] == 2 and totals["resume.exported"] == 1 and totals["auth.register"] == 1
        assert "auth.login" not in totals  # only product events are counted
        assert set(UsageCounter.__table__.columns.keys()) == {"id", "day", "event", "count"}  # nothing personal
        db.query(User).update({"role": "admin"})
        db.commit()
    out = client.get("/api/v1/admin/analytics?days=7").json()
    assert out["enabled"] and out["totals"]["resume.created"] == 2
    assert "alex" not in json.dumps(out)

    monkeypatch.setattr(get_settings(), "analytics_enabled", False)
    client.post("/api/v1/resumes", json={"title": "Three"})
    assert client.get("/api/v1/admin/analytics").json()["totals"]["resume.created"] == 2


def test_health_endpoints(client):
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").status_code in (200, 503)
