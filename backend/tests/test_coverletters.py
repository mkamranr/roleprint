from __future__ import annotations

from datetime import date

from app.modules.coverletters.starter import build_starter, format_date
from app.modules.documents.validate import extract_docx_text, extract_pdf_text
from tests.conftest import seed_profile
from tests.test_jobmatch import JD


def _app_with_analysis(c, country: str = "GB") -> tuple[dict, dict]:
    seed_profile(c)
    app = c.post("/api/v1/applications", json={"company": "Acme", "role": "ML Engineer", "country_code": country,
                                                "job_description": JD}).json()
    a = c.post("/api/v1/job-match/analyze", json={"application_id": app["id"]}).json()
    return app, a


def test_starter_uses_only_career_dna_facts(client):
    app, a = _app_with_analysis(client)
    r = client.post("/api/v1/cover-letters", json={"application_id": app["id"]})
    assert r.status_code == 201, r.text
    cl = r.json()
    assert cl["job_analysis_id"] == a["id"] and cl["country_code"] == "GB"
    text = " ".join(cl["content"]["paragraphs"])
    assert "ML Engineer position at Acme" in text
    assert cl["content"]["closing"] == "Kind regards,"
    assert cl["content"]["sender"]["email"] == "alex@example.com"
    # every quoted experience fact appears in the letter, and the profile's bullets are the only source
    profile = client.get("/api/v1/profile").json()
    bullets = {b["text"] for e in profile["experiences"] for b in e["bullets"]}
    exp_sources = [s for s in cl["sources"] if s["kind"] == "experience"]
    assert exp_sources and all(s["text"] in bullets for s in exp_sources)
    for s in exp_sources:
        assert s["text"].rstrip(".")[1:40] in text
    # the "why this company" part is left for the user, never invented
    assert cl["placeholders"] == 1 and "[Add one or two sentences" in text
    assert "Rust" not in text and "Terraform" not in text  # gaps are never claimed


def test_starter_without_job_and_us_conventions():
    profile = {"profile": {"full_name": "Sam", "headline": "", "email": "", "phone": "", "location": ""},
               "experiences": [], "skills": []}
    content, sources = build_starter(profile, role="", company="", country="US", today=date(2026, 3, 4))
    assert content["date"] == "March 4, 2026" and content["closing"] == "Sincerely,"
    assert "[Job title]" in content["paragraphs"][0] and sources == []
    assert format_date(date(2026, 3, 4), "DE") == "4 March 2026"


def test_export_blocked_until_placeholders_replaced(client):
    app, _ = _app_with_analysis(client)
    cl = client.post("/api/v1/cover-letters", json={"application_id": app["id"]}).json()
    blocked = client.post(f"/api/v1/cover-letters/{cl['id']}/export/pdf")
    assert blocked.status_code == 422 and blocked.json()["error"]["code"] == "placeholders_remain"
    assert blocked.json()["error"]["details"]["placeholders"]
    content = cl["content"] | {"paragraphs": [p for p in cl["content"]["paragraphs"] if not p.startswith("[")]
                               + ["Your work on fraud detection matters to me."]}
    up = client.patch(f"/api/v1/cover-letters/{cl['id']}", json={"lock_version": cl["lock_version"], "content": content})
    assert up.status_code == 200 and up.json()["placeholders"] == 0
    pdf = client.post(f"/api/v1/cover-letters/{cl['id']}/export/pdf")
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert "attachment" in pdf.headers["content-disposition"]
    text, pages = extract_pdf_text(pdf.content)
    assert pages == 1 and "Alex Johnson" in text and "fraud detection matters" in text
    docx = client.post(f"/api/v1/cover-letters/{cl['id']}/export/docx")
    assert docx.status_code == 200 and "Kind regards," in extract_docx_text(docx.content)
    plain = client.get(f"/api/v1/cover-letters/{cl['id']}/plain-text").text
    assert plain.startswith("Alex Johnson") and "Dear Hiring Manager," in plain


def test_blank_letter_conflict_and_validation(client):
    seed_profile(client)
    cl = client.post("/api/v1/cover-letters", json={"starter": False, "title": "Generic"}).json()
    assert cl["content"]["paragraphs"] == [] and cl["title"] == "Generic"
    empty = client.post(f"/api/v1/cover-letters/{cl['id']}/export/pdf")
    assert empty.status_code == 422 and empty.json()["error"]["code"] == "empty_letter"
    ok = client.patch(f"/api/v1/cover-letters/{cl['id']}", json={"lock_version": cl["lock_version"], "title": "New"})
    assert ok.status_code == 200
    stale = client.patch(f"/api/v1/cover-letters/{cl['id']}", json={"lock_version": cl["lock_version"], "title": "Old"})
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "edit_conflict"
    bad = client.patch(f"/api/v1/cover-letters/{cl['id']}", json={"lock_version": ok.json()["lock_version"],
                                                                   "template_slug": "nope"})
    assert bad.status_code == 400
    assert client.post("/api/v1/cover-letters", json={"unknown": 1}).status_code == 422


def test_cover_letter_isolation(client, other_client):
    app, a = _app_with_analysis(client)
    cl = client.post("/api/v1/cover-letters", json={"application_id": app["id"]}).json()
    lid = cl["id"]
    assert other_client.get(f"/api/v1/cover-letters/{lid}").status_code == 404
    assert other_client.patch(f"/api/v1/cover-letters/{lid}", json={"lock_version": 1, "title": "x"}).status_code == 404
    assert other_client.post(f"/api/v1/cover-letters/{lid}/export/pdf").status_code == 404
    assert other_client.get(f"/api/v1/cover-letters/{lid}/plain-text").status_code == 404
    assert other_client.delete(f"/api/v1/cover-letters/{lid}").status_code == 404
    assert other_client.post("/api/v1/cover-letters", json={"application_id": app["id"]}).status_code == 404
    assert other_client.post("/api/v1/cover-letters", json={"job_analysis_id": a["id"]}).status_code == 404
    assert other_client.get("/api/v1/cover-letters").json() == []
    assert client.delete(f"/api/v1/cover-letters/{lid}").status_code == 204


def test_application_pack_pin_and_history(client, other_client):
    app, a = _app_with_analysis(client, country="DE")
    resume = client.post("/api/v1/resumes", json={"title": "For Acme", "target_country": "DE"}).json()
    client.patch(f"/api/v1/applications/{app['id']}", json={"resume_id": resume["id"]})
    client.post("/api/v1/cover-letters", json={"application_id": app["id"]})

    pin = client.post(f"/api/v1/applications/{app['id']}/pin-version")
    assert pin.status_code == 200, pin.text
    pack = client.get(f"/api/v1/applications/{app['id']}/pack").json()
    assert pack["resume"]["id"] == resume["id"] and pack["resume_version"]["id"] == pin.json()["id"]
    assert pack["resume_changed_since_pin"] is False
    assert len(pack["cover_letters"]) == 1 and pack["analyses"][0]["id"] == a["id"]
    assert "Experience with Go or Rust" in pack["analyses"][0]["gaps"]
    assert pack["country"]["doc_label"] == "CV (Lebenslauf)"
    assert pack["application"]["job_description"] == JD.strip()

    # editing the resume afterwards is detected; the pinned snapshot is unchanged
    r = client.get(f"/api/v1/resumes/{resume['id']}").json()
    content = r["content"] | {"header": r["content"]["header"] | {"headline": "Changed"}}
    client.patch(f"/api/v1/resumes/{resume['id']}", json={"lock_version": r["lock_version"], "content": content})
    assert client.get(f"/api/v1/applications/{app['id']}/pack").json()["resume_changed_since_pin"] is True

    # status history
    client.patch(f"/api/v1/applications/{app['id']}", json={"status": "applied"})
    client.patch(f"/api/v1/applications/{app['id']}", json={"status": "applied"})  # no duplicate event
    client.patch(f"/api/v1/applications/{app['id']}", json={"status": "interview"})
    hist = client.get(f"/api/v1/applications/{app['id']}/pack").json()["application"]["status_history"]
    assert [h["status"] for h in hist] == ["planned", "applied", "interview"]

    # switching resume clears the pin
    other = client.post("/api/v1/resumes", json={"title": "Other"}).json()
    after = client.patch(f"/api/v1/applications/{app['id']}", json={"resume_id": other["id"]}).json()
    assert after["resume_version_id"] is None

    assert other_client.get(f"/api/v1/applications/{app['id']}/pack").status_code == 404
    assert other_client.post(f"/api/v1/applications/{app['id']}/pin-version").status_code == 404


def test_pin_requires_resume_and_account_export(client):
    seed_profile(client)
    app = client.post("/api/v1/applications", json={"company": "A", "role": "B"}).json()
    r = client.post(f"/api/v1/applications/{app['id']}/pin-version")
    assert r.status_code == 400 and r.json()["error"]["code"] == "no_resume"
    client.post("/api/v1/cover-letters", json={"application_id": app["id"]})
    exp = client.get("/api/v1/account/export").json()
    assert len(exp["cover_letters"]) == 1 and exp["applications"][0]["company"] == "A"
