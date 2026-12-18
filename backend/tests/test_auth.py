from __future__ import annotations

import re

from app.main import app
from tests.conftest import PASSWORD, ApiClient, make_client


def test_health():
    c = ApiClient(app)
    assert c.get("/health/live").json() == {"status": "ok"}


def test_register_login_me_logout(client):
    me = client.get("/api/v1/me").json()
    assert me["user"]["email"] == "alex@example.com"
    assert me["user"]["onboarded"] is False
    assert me["ai_available"] is False

    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/me").status_code == 401

    fresh = ApiClient(app)
    r = fresh.post("/api/v1/auth/login", json={"email": "ALEX@example.com", "password": PASSWORD})
    assert r.status_code == 200
    assert fresh.get("/api/v1/me").status_code == 200


def test_duplicate_email_and_bad_password(client):
    c = ApiClient(app)
    r = c.post("/api/v1/auth/register", json={"email": "alex@example.com", "password": PASSWORD})
    assert r.status_code == 409 and r.json()["error"]["code"] == "email_taken"
    r = c.post("/api/v1/auth/login", json={"email": "alex@example.com", "password": "wrong-password-1"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_credentials"


def test_weak_password_rejected():
    c = ApiClient(app)
    r = c.post("/api/v1/auth/register", json={"email": "x@example.com", "password": "onlyletters"})
    assert r.status_code == 422


def test_csrf_required_for_state_changes(client):
    r = client.patch("/api/v1/settings", json={"country_code": "ae"}, headers={"X-CSRF-Token": "bogus"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_failed"
    r = client.patch("/api/v1/settings", json={"country_code": "ae", "complete_onboarding": True})
    assert r.status_code == 200
    assert r.json()["settings"]["country_code"] == "AE"
    assert r.json()["user"]["onboarded"] is True


def test_login_rate_limited():
    make_client("rl@example.com")
    c = ApiClient(app)
    codes = [c.post("/api/v1/auth/login", json={"email": "rl@example.com", "password": "wrong-pass-123"}).status_code
             for _ in range(12)]
    assert 429 in codes


def test_password_reset_flow(monkeypatch):
    captured = {}

    def fake_send(to, subject, body, dev_link=None):
        captured["link"] = dev_link

    monkeypatch.setattr("app.modules.identity.service.send_email", fake_send)
    make_client("reset@example.com")
    c = ApiClient(app)
    assert c.post("/api/v1/auth/forgot-password", json={"email": "reset@example.com"}).status_code == 202
    token = re.search(r"token=([\w-]+)", captured["link"]).group(1)
    assert c.post("/api/v1/auth/reset-password", json={"token": token, "password": "N3w-password-ok"}).status_code == 200
    # single-use
    r = c.post("/api/v1/auth/reset-password", json={"token": token, "password": "N3w-password-ok2"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_token"
    assert c.post("/api/v1/auth/login", json={"email": "reset@example.com", "password": "N3w-password-ok"}).status_code == 200


def test_unknown_email_reset_does_not_leak():
    c = ApiClient(app)
    assert c.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"}).status_code == 202


def test_email_verification(monkeypatch):
    captured = {}
    monkeypatch.setattr("app.modules.identity.service.send_email",
                        lambda to, subject, body, dev_link=None: captured.setdefault("link", dev_link))
    c = make_client("verify@example.com")
    token = re.search(r"token=([\w-]+)", captured["link"]).group(1)
    assert c.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    assert c.get("/api/v1/me").json()["user"]["email_verified"] is True


def test_logout_all_revokes_other_sessions(client):
    second = ApiClient(app)
    second.post("/api/v1/auth/login", json={"email": "alex@example.com", "password": PASSWORD})
    assert second.get("/api/v1/me").status_code == 200
    assert client.post("/api/v1/auth/logout-all").status_code == 204
    assert second.get("/api/v1/me").status_code == 401


def test_account_export_and_delete(client):
    client.patch("/api/v1/profile", json={"headline": "Engineer"})
    data = client.get("/api/v1/account/export").json()
    assert data["format"] == "roleprint.account.v1"
    assert data["profile"]["profile"]["headline"] == "Engineer"
    r = client.post("/api/v1/account/delete", json={"password": "wrong", "confirm": "DELETE"})
    assert r.status_code == 401
    r = client.post("/api/v1/account/delete", json={"password": PASSWORD, "confirm": "DELETE"})
    assert r.status_code == 204
    c = ApiClient(app)
    assert c.post("/api/v1/auth/login", json={"email": "alex@example.com", "password": PASSWORD}).status_code == 401
