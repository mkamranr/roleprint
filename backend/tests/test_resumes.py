from __future__ import annotations

from tests.conftest import seed_profile


def _create(c, title="General", template="meridian"):
    r = c.post("/api/v1/resumes", json={"title": title, "target_role": "AI Engineer", "target_country": "nl",
                                        "template_slug": template})
    assert r.status_code == 201, r.text
    return r.json()


def test_create_from_profile(client):
    seed_profile(client)
    r = _create(client)
    assert r["target_country"] == "NL"
    assert r["latest_version_no"] == 1
    types = [s["type"] for s in r["content"]["sections"]]
    assert types[:4] == ["summary", "experience", "skills", "education"]
    exp = next(s for s in r["content"]["sections"] if s["type"] == "experience")
    assert exp["items"][0]["bullets"][1] == "Designed scalable ML pipelines."
    assert r["content"]["header"]["links"][0]["label"] == "LinkedIn"


def test_template_priority_orders_sections(client):
    seed_profile(client)
    r = _create(client, template="graduate")
    assert [s["type"] for s in r["content"]["sections"]][:3] == ["summary", "education", "projects"]


def test_two_versions_from_one_profile_are_independent(client):
    seed_profile(client)
    a, b = _create(client, "A"), _create(client, "B")
    content = a["content"]
    content["sections"][0]["text"] = "Edited summary only in A."
    r = client.patch(f"/api/v1/resumes/{a['id']}", json={"lock_version": a["lock_version"], "content": content})
    assert r.status_code == 200
    assert client.get(f"/api/v1/resumes/{b['id']}").json()["content"]["sections"][0]["text"] != "Edited summary only in A."
    # Career DNA is untouched by resume edits.
    assert "Edited summary" not in client.get("/api/v1/profile").json()["profile"]["summary"]


def test_autosave_conflict(client):
    seed_profile(client)
    r = _create(client)
    ok = client.patch(f"/api/v1/resumes/{r['id']}", json={"lock_version": r["lock_version"], "title": "New"})
    assert ok.status_code == 200 and ok.json()["lock_version"] == r["lock_version"] + 1
    stale = client.patch(f"/api/v1/resumes/{r['id']}", json={"lock_version": r["lock_version"], "title": "Stale"})
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "edit_conflict"


def test_template_switch_keeps_content(client):
    seed_profile(client)
    r = _create(client)
    for slug in ["executive", "creative", "compact"]:
        r2 = client.patch(f"/api/v1/resumes/{r['id']}", json={"lock_version": r["lock_version"], "template_slug": slug}).json()
        assert r2["template_slug"] == slug
        assert r2["content"] == r["content"]
        r = r2
    bad = client.patch(f"/api/v1/resumes/{r['id']}", json={"lock_version": r["lock_version"], "template_slug": "nope"})
    assert bad.status_code == 400


def test_versions_are_immutable_and_restore_creates_new(client):
    seed_profile(client)
    r = _create(client)
    v1 = client.get(f"/api/v1/resumes/{r['id']}/versions").json()[0]
    content = r["content"]
    content["sections"][0]["text"] = "Changed later."
    r = client.patch(f"/api/v1/resumes/{r['id']}", json={"lock_version": r["lock_version"], "content": content}).json()
    v1_detail = client.get(f"/api/v1/resumes/{r['id']}/versions/{v1['id']}").json()
    assert v1_detail["content"]["sections"][0]["text"] != "Changed later."

    client.post(f"/api/v1/resumes/{r['id']}/versions", json={"change_summary": "Edited summary"})
    restored = client.post(f"/api/v1/resumes/{r['id']}/versions/{v1['id']}/restore").json()
    assert restored["content"]["sections"][0]["text"] == v1_detail["content"]["sections"][0]["text"]
    versions = client.get(f"/api/v1/resumes/{r['id']}/versions").json()
    assert [v["version_no"] for v in versions] == [3, 2, 1]
    assert versions[0]["source_type"] == "restored"

    cmp = client.get(f"/api/v1/resumes/{r['id']}/versions/compare",
                     params={"a": versions[2]["id"], "b": versions[1]["id"]}).json()
    summary = next(s for s in cmp["sections"] if s["section"] == "Professional Summary")
    assert summary["status"] == "changed" and "Changed later." in summary["added"]


def test_duplicate_archive_delete(client):
    seed_profile(client)
    r = _create(client)
    d = client.post(f"/api/v1/resumes/{r['id']}/duplicate", json={}).json()
    assert d["title"] == "General (copy)" and d["source_type"] == "duplicated"
    client.patch(f"/api/v1/resumes/{d['id']}", json={"lock_version": d["lock_version"], "status": "archived"})
    assert len(client.get("/api/v1/resumes", params={"status": "active"}).json()) == 1
    assert client.delete(f"/api/v1/resumes/{d['id']}").status_code == 204
    assert len(client.get("/api/v1/resumes").json()) == 1


def test_refresh_from_profile(client):
    seed_profile(client)
    r = _create(client)
    client.post("/api/v1/profile/experiences", json={"title": "Consultant", "employer": "Freelance"})
    # Existing resume is not silently changed...
    assert len(next(s for s in client.get(f"/api/v1/resumes/{r['id']}").json()["content"]["sections"]
                    if s["type"] == "experience")["items"]) == 1
    # ...until the user explicitly pulls updates.
    r2 = client.post(f"/api/v1/resumes/{r['id']}/refresh-from-profile", json={"lock_version": r["lock_version"]}).json()
    assert len(next(s for s in r2["content"]["sections"] if s["type"] == "experience")["items"]) == 2


def test_resume_isolation(client, other_client):
    seed_profile(client)
    r = _create(client)
    rid = r["id"]
    assert other_client.get(f"/api/v1/resumes/{rid}").status_code == 404
    assert other_client.patch(f"/api/v1/resumes/{rid}", json={"lock_version": 1, "title": "x"}).status_code == 404
    assert other_client.delete(f"/api/v1/resumes/{rid}").status_code == 404
    assert other_client.get(f"/api/v1/resumes/{rid}/versions").status_code == 404
    assert other_client.post(f"/api/v1/resumes/{rid}/duplicate", json={}).status_code == 404
    assert other_client.post(f"/api/v1/resumes/{rid}/export", json={"format": "pdf"}).status_code == 404
    assert other_client.get("/api/v1/resumes").json() == []


def test_dashboard(client):
    seed_profile(client)
    _create(client)
    client.post("/api/v1/applications", json={"company": "Tech B.V.", "role": "AI Engineer", "status": "applied"})
    d = client.get("/api/v1/dashboard").json()
    assert d["greeting_name"] == "Alex"
    assert d["completeness"]["score"] == 100
    assert len(d["recent_resumes"]) == 1 and len(d["active_applications"]) == 1
