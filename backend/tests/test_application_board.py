"""Moving applications between stages on the tracker board.

The board (drag and drop, or a card's "Move to" menu) changes the stage through the existing
PATCH /applications/{id} path, sending only the status — plus the date applied when a card without
one moves into Applied. These tests pin down that this path changes nothing else.
"""
from __future__ import annotations

from app.main import app
from tests.conftest import ApiClient, make_client


def _app(c, **extra) -> dict:
    body = {"company": "Acme", "role": "Engineer", "notes": "keep me", "job_description": "Build things.",
            "country_code": "AE"} | extra
    r = c.post("/api/v1/applications", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _get(c, app_id: str) -> dict:
    return next(a for a in c.get("/api/v1/applications").json() if a["id"] == app_id)


def test_moving_changes_only_the_status_and_records_history(client):
    a = _app(client)
    r = client.patch(f"/api/v1/applications/{a['id']}", json={"status": "interview"})
    assert r.status_code == 200, r.text
    moved = r.json()
    assert moved["status"] == "interview"
    for field in ("company", "role", "notes", "job_description", "country_code", "applied_on", "resume_id"):
        assert moved[field] == a[field], field
    assert moved["applied_on"] == "", "no date unless it moves to Applied"
    assert moved["updated_at"] >= a["updated_at"]
    assert [h["status"] for h in moved["status_history"]] == ["planned", "interview"]
    # Moving to the stage it is already in records nothing new.
    again = client.patch(f"/api/v1/applications/{a['id']}", json={"status": "interview"}).json()
    assert [h["status"] for h in again["status_history"]] == ["planned", "interview"]
    # The moved card is listed first (the board puts the latest change on top).
    _app(client, company="Older")
    client.patch(f"/api/v1/applications/{a['id']}", json={"status": "offer"})
    assert client.get("/api/v1/applications").json()[0]["id"] == a["id"]


def test_moving_to_applied_sets_the_chosen_date_and_keeps_an_existing_one(client):
    undated = _app(client)
    r = client.patch(f"/api/v1/applications/{undated['id']}", json={"status": "applied", "applied_on": "2026-12-01"})
    assert r.status_code == 200, r.text
    assert r.json()["applied_on"] == "2026-12-01"
    assert _get(client, undated["id"])["applied_on"] == "2026-12-01"
    assert [h["status"] for h in r.json()["status_history"]] == ["planned", "applied"]

    # A card that already has a date moves with the status alone; the date is untouched.
    dated = _app(client, status="interview", applied_on="2026-11-15")
    r = client.patch(f"/api/v1/applications/{dated['id']}", json={"status": "applied"})
    assert r.json()["status"] == "applied" and r.json()["applied_on"] == "2026-11-15"


def test_bad_input_other_users_and_missing_csrf_are_rejected(client, other_client):
    a = _app(client)
    url = f"/api/v1/applications/{a['id']}"
    assert client.patch(url, json={"status": "hired"}).status_code == 422
    assert client.patch(url, json={"status": "applied", "applied_on": "yesterday"}).status_code == 422
    assert other_client.patch(url, json={"status": "offer"}).status_code == 404
    no_csrf = client.patch(url, json={"status": "offer"}, headers={"X-CSRF-Token": "wrong"})
    assert no_csrf.status_code == 403
    after = _get(client, a["id"])
    assert after["status"] == "planned" and after["applied_on"] == ""
    assert [h["status"] for h in after["status_history"]] == ["planned"]
    # The other user cannot see it either.
    assert all(x["id"] != a["id"] for x in other_client.get("/api/v1/applications").json())


def test_anonymous_cannot_move():
    anon = ApiClient(app)
    owner = make_client("owner@example.com", "Owner")
    a = _app(owner)
    assert anon.patch(f"/api/v1/applications/{a['id']}", json={"status": "offer"}).status_code in (401, 403)
    assert _get(owner, a["id"])["status"] == "planned"
