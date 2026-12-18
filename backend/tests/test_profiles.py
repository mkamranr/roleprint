from __future__ import annotations

from tests.conftest import seed_profile


def test_profile_crud_and_completeness(client):
    p = client.get("/api/v1/profile").json()
    assert p["profile"]["email"] == "alex@example.com"  # prefilled from account
    assert p["completeness"]["score"] < 50

    seed_profile(client)
    p = client.get("/api/v1/profile").json()
    assert len(p["experiences"]) == 1
    assert [b["text"] for b in p["experiences"][0]["bullets"]][0] == "Lead AI projects for enterprise solutions."
    assert p["profile"]["linkedin"] == "https://linkedin.com/in/alex"
    assert p["completeness"]["score"] == 100


def test_validation_rejects_bad_dates_and_urls(client):
    r = client.post("/api/v1/profile/experiences", json={"title": "x", "employer": "y", "start_date": "2020-13"})
    assert r.status_code == 422
    r = client.post("/api/v1/profile/experiences",
                    json={"title": "x", "employer": "y", "start_date": "2021-01", "end_date": "2020-01"})
    assert r.status_code == 422
    r = client.patch("/api/v1/profile", json={"website": "javascript:alert(1)"})
    assert r.status_code == 422
    r = client.post("/api/v1/profile/skills", json={"name": "Python", "owner_id": "x"})
    assert r.status_code == 422  # unexpected fields rejected


def test_update_delete_reorder(client):
    ids = [client.post("/api/v1/profile/skills", json={"name": n}).json()["id"] for n in ["A", "B", "C"]]
    r = client.patch(f"/api/v1/profile/skills/{ids[0]}", json={"name": "A2", "proficiency": "expert"})
    assert r.json()["name"] == "A2"
    r = client.post("/api/v1/profile/skills/reorder", json={"ids": list(reversed(ids))})
    assert [s["name"] for s in r.json()] == ["C", "B", "A2"]
    assert client.post("/api/v1/profile/skills/reorder", json={"ids": ids[:2]}).status_code == 400
    assert client.delete(f"/api/v1/profile/skills/{ids[1]}").status_code == 204
    assert len(client.get("/api/v1/profile").json()["skills"]) == 2


def test_cross_account_isolation(client, other_client):
    exp = seed_profile(client)
    eid = exp["id"]
    assert other_client.patch(f"/api/v1/profile/experiences/{eid}",
                              json={"title": "Hacked", "employer": "Evil"}).status_code == 404
    assert other_client.delete(f"/api/v1/profile/experiences/{eid}").status_code == 404
    assert other_client.get("/api/v1/profile").json()["experiences"] == []
    # Evidence links to another user's entries are silently dropped.
    s = other_client.post("/api/v1/profile/skills", json={"name": "X", "evidence_experience_ids": [eid]}).json()
    assert s["evidence_experience_ids"] == []
    assert client.get("/api/v1/profile").json()["experiences"][0]["title"] == "Senior AI Engineer"


def test_skill_evidence_links(client):
    exp = seed_profile(client)
    s = client.post("/api/v1/profile/skills", json={"name": "NLP", "evidence_experience_ids": [exp["id"]]}).json()
    assert s["evidence_experience_ids"] == [exp["id"]]


def test_profile_export_import_roundtrip(client, other_client):
    seed_profile(client)
    exported = client.get("/api/v1/profile/export").json()
    assert exported["format"] == "roleprint.profile.v1"
    r = other_client.post("/api/v1/profile/import", json=exported)
    assert r.status_code == 200, r.text
    imported = r.json()
    assert imported["profile"]["headline"] == "Senior AI Engineer"
    assert len(imported["experiences"][0]["bullets"]) == 3
    assert len(imported["skills"]) == 5
