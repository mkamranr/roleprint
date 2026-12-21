from __future__ import annotations

import copy

import pytest

from app.modules.countries.catalog import get_pack
from app.modules.quality.checks import run_checks
from app.modules.templates.catalog import TEMPLATES, get_template
from tests.conftest import seed_profile
from tests.test_jobmatch import JD


def _resume(c, **kw) -> dict:
    seed_profile(c)
    body = {"title": "Quality test", "template_slug": "meridian", "target_country": "GB"} | kw
    return c.post("/api/v1/resumes", json=body).json()


def _keys(result: dict) -> dict[str, str]:
    return {c["key"].split(":")[0]: c["status"] for c in result["checks"]}


def test_clean_resume_has_no_failures(client):
    r = _resume(client)
    q = client.get(f"/api/v1/resumes/{r['id']}/quality")
    assert q.status_code == 200, q.text
    body = q.json()
    assert body["counts"]["fail"] == 0, [c for c in body["checks"] if c["status"] == "fail"]
    k = _keys(body)
    assert k["contact"] == "pass" and k["template"] == "pass" and k["spelling"] == "pass"
    assert "not predict" in body["note"] or "don't predict" in body["note"]
    assert k["unsupported_skills"] == "info"  # seeded skills have no linked evidence


def test_bad_resume_triggers_each_group():
    content = {
        "header": {"full_name": "", "email": "not-an-email", "phone": ""},
        "sections": [
            {"id": "s1", "type": "summary", "title": "About Myself", "text": "I am responsible for optimizing things.", "items": []},
            {"id": "s2", "type": "experience", "title": "Experience", "items": [
                {"id": "e1", "title": "Engineer", "subtitle": "Acme", "start_date": "2022-05", "end_date": "2021",
                 "bullets": ["Built a data platform for analytics teams across the company",
                             "Built a data platform for the analytics teams across the company",
                             "Built dashboards", "Built pipelines", "Built " + "very " * 40 + "long thing"]},
                {"id": "e2", "title": "Analyst", "subtitle": "Beta", "start_date": "", "end_date": "", "bullets": []},
            ]},
            {"id": "s3", "type": "projects", "title": "Projects", "items": []},
            {"id": "s4", "type": "skills", "title": "Skills", "items": [{"id": f"k{i}", "title": f"Skill {i}"} for i in range(31)]},
            {"id": "s5", "type": "awards", "title": "Hidden", "visible": False, "items": []},
        ],
    }
    res = run_checks(content, get_template("creative"), pack=get_pack("GB"))
    k = _keys(res)
    assert k["contact"] == "fail" and k["email_format"] == "fail"
    assert k["missing"] == "warn"  # no education
    assert k["empty"] == "fail"  # empty projects section
    assert k["order"] == "fail" and k["no_start"] == "warn" and k["no_end"] == "warn"
    assert k["mixed_precision"] == "info"
    assert k["heading"] == "warn"  # "About Myself"
    assert k["template"] == "warn" and k["hidden"] == "info"
    assert k["dup"] == "warn" and k["verb"] == "info"
    assert k["long"] == "warn" and k["first_person"] == "info" and k["weak_phrasing"] == "warn"
    assert k["many_skills"] == "warn"
    assert k["spelling"] == "warn"  # "optimizing" on a UK resume
    assert res["counts"]["fail"] >= 4
    assert all(c["status"] in {"pass", "warn", "fail", "info"} and c["title"] for c in res["checks"])


def test_uk_spelling_on_us_resume_and_personal_details():
    content = {"header": {"full_name": "A", "email": "a@b.co", "phone": "1"}, "sections": [
        {"id": "s", "type": "summary", "title": "Summary", "text": "Optimised the organisation. Marital status: married."}]}
    k = _keys(run_checks(content, get_template("meridian"), pack=get_pack("US")))
    assert k["spelling"] == "warn" and k["personal"] == "warn"
    assert _keys(run_checks(content, get_template("meridian")))["no_country"] == "info"


def test_keyword_comparison_with_saved_analysis(client, other_client):
    r = _resume(client)
    a = client.post("/api/v1/job-match/analyze", json={"jd_text": JD, "title": "ML Engineer"}).json()
    q = client.get(f"/api/v1/resumes/{r['id']}/quality", params={"job_analysis_id": a["id"]}).json()
    kw = {c["key"]: c for c in q["checks"] if c["group"] == "keywords"}
    assert "Python" in kw["kw_present"]["message"]
    assert "Rust" in kw["kw_missing"]["message"]
    # another user's analysis or resume is never readable
    assert other_client.get(f"/api/v1/resumes/{r['id']}/quality").status_code == 404
    other = _resume(other_client)
    assert other_client.get(f"/api/v1/resumes/{other['id']}/quality",
                            params={"job_analysis_id": a["id"]}).status_code == 404


@pytest.mark.parametrize("slug", [t["slug"] for t in TEMPLATES])
def test_extraction_check_passes_for_every_template(client, slug):
    r = _resume(client, template_slug=slug)
    before = client.get(f"/api/v1/resumes/{r['id']}/exports").json()
    res = client.post(f"/api/v1/resumes/{r['id']}/quality/extraction", json={})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["passed"], body["checks"]
    assert body["page_count"] >= 1 and "Alex Johnson" in body["text_preview"]
    assert client.get(f"/api/v1/resumes/{r['id']}/exports").json() == before  # nothing stored


def test_extraction_docx_and_isolation(client, other_client):
    r = _resume(client)
    assert client.post(f"/api/v1/resumes/{r['id']}/quality/extraction", json={"format": "docx"}).json()["passed"]
    assert other_client.post(f"/api/v1/resumes/{r['id']}/quality/extraction", json={}).status_code == 404


def test_checks_do_not_mutate_content():
    content = {"header": {"full_name": "A"}, "sections": [{"id": "s", "type": "skills", "title": "Skills", "items": []}]}
    snapshot = copy.deepcopy(content)
    run_checks(content, get_template("meridian"), pack=get_pack("DE"))
    assert content == snapshot
