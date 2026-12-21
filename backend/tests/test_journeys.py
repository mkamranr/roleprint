"""Phase 8 acceptance: every core journey completes end to end with AI switched off (the default)."""
from __future__ import annotations

from app.modules.documents.validate import extract_docx_text, extract_pdf_text
from tests.conftest import PASSWORD, ApiClient, app, make_client
from tests.test_jobmatch import JD

RESUME_TXT = b"""Sam Rivera
sam.rivera@example.com | +44 20 7946 0000 | London

SUMMARY
Machine learning engineer focused on production data systems.

EXPERIENCE
Machine Learning Engineer, Contoso Analytics
Mar 2020 - Present
- Built Python and PyTorch training pipelines on AWS.
- Deployed models with Docker and Kubernetes, reducing release time by 40%.

EDUCATION
MSc Computer Science, University of Leeds, 2019

SKILLS
Python, PyTorch, AWS, Docker, Kubernetes, SQL
"""


def test_core_journey_without_ai():
    c = make_client("sam@example.com", "Sam Rivera")

    # AI is unavailable and refuses cleanly, without breaking anything else.
    assert c.get("/api/v1/me").json()["ai_available"] is False
    assert c.get("/api/v1/ai/status").json()["available"] is False

    # 1. Import an existing resume, review it, and confirm it into Career DNA.
    imp = c.post("/api/v1/imports", files={"file": ("cv.txt", RESUME_TXT, "text/plain")})
    assert imp.status_code == 201, imp.text
    assert imp.json()["status"] == "parsed"
    reviewed = {"mode": "merge", "data": {
        "profile": {"headline": "Machine Learning Engineer", "summary": "Machine learning engineer focused on production data systems."},
        "experiences": [{"title": "Machine Learning Engineer", "employer": "Contoso Analytics", "start_date": "2020-03",
                         "is_current": True, "bullets": [
                             {"text": "Built Python and PyTorch training pipelines on AWS."},
                             {"text": "Deployed models with Docker and Kubernetes, reducing release time by 40%."}]}],
        "education": [{"institution": "University of Leeds", "qualification": "MSc Computer Science", "end_date": "2019"}],
        "skills": [{"name": n} for n in ("Python", "PyTorch", "AWS", "Docker", "Kubernetes", "SQL")],
    }}
    assert c.post(f"/api/v1/imports/{imp.json()['id']}/confirm", json=reviewed).status_code == 200
    profile = c.get("/api/v1/profile").json()
    assert profile["experiences"][0]["employer"] == "Contoso Analytics" and len(profile["skills"]) == 6

    # 2. Build a resume from Career DNA, check quality, and export both formats with verification.
    resume = c.post("/api/v1/resumes", json={"title": "ML Engineer resume"})
    assert resume.status_code == 201, resume.text
    rid = resume.json()["id"]
    quality = c.get(f"/api/v1/resumes/{rid}/quality")
    assert quality.status_code == 200
    assert not [k for k in quality.json()["checks"] if k["status"] == "fail" and k["group"] == "content"]
    for fmt in ("pdf", "docx"):
        ex = c.post(f"/api/v1/resumes/{rid}/export", json={"format": fmt})
        assert ex.status_code == 201, ex.text
        assert ex.json()["validation"]["passed"], ex.json()["validation"]["checks"]
        blob = c.get(f"/api/v1/exports/{ex.json()['id']}/download").content
        text = extract_pdf_text(blob)[0] if fmt == "pdf" else extract_docx_text(blob)
        assert "Contoso Analytics" in text and "Sam Rivera" in text

    # 3. Track an application, analyse the job against Career DNA, and tailor a new resume.
    application = c.post("/api/v1/applications", json={"company": "Acme", "role": "ML Engineer",
                                                       "job_description": JD, "country_code": "GB"}).json()
    analysis = c.post("/api/v1/job-match/analyze", json={"application_id": application["id"]})
    assert analysis.status_code == 201, analysis.text
    result = analysis.json()["result"]
    assert result["coverage"]["components"] and any(r["status"] == "supported" for r in result["requirements"])
    tailored = c.post(f"/api/v1/job-match/{analysis.json()['id']}/tailor",
                      json={"accepted": [s["id"] for s in result["suggestions"]]})
    assert tailored.status_code == 201, tailored.text
    after = c.get("/api/v1/profile").json()
    assert after["experiences"] == profile["experiences"] and after["skills"] == profile["skills"]  # Career DNA untouched

    # 4. Write a cover letter grounded in the profile, fill its placeholders, and export it.
    letter = c.post("/api/v1/cover-letters", json={"application_id": application["id"]}).json()
    content = letter["content"] | {"paragraphs": [p for p in letter["content"]["paragraphs"] if "[" not in p]
                                   + ["I would bring the same care for reliable ML systems to Acme."]}
    saved = c.patch(f"/api/v1/cover-letters/{letter['id']}", json={"lock_version": letter["lock_version"], "content": content})
    assert saved.status_code == 200 and saved.json()["placeholders"] == 0
    assert c.post(f"/api/v1/cover-letters/{letter['id']}/export/pdf").status_code == 200

    # 5. The application pack brings it together.
    pack = c.get(f"/api/v1/applications/{application['id']}/pack")
    assert pack.status_code == 200

    # No AI was involved anywhere: no version was produced by an AI action.
    for r in c.get("/api/v1/resumes").json():
        assert all(v["source_type"] != "ai" for v in c.get(f"/api/v1/resumes/{r['id']}/versions").json())
    for action in ("summary", "bullets", "cover_letter", "interview"):
        assert c.post(f"/api/v1/ai/actions/{action}", json={"resume_id": rid}).status_code == 403

    # 6. Data portability and erasure.
    export = c.get("/api/v1/account/export").json()
    assert export["format"] == "roleprint.account.v1" and len(export["resumes"]) >= 2
    assert c.post("/api/v1/account/delete", json={"password": PASSWORD, "confirm": "DELETE"}).status_code == 204
    assert ApiClient(app).post("/api/v1/auth/login", json={"email": "sam@example.com", "password": PASSWORD}).status_code == 401
