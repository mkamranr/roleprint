from __future__ import annotations

from app.modules.countries.catalog import COUNTRY_PACKS
from app.modules.jobmatch.analyze import analyze_job_description
from app.modules.jobmatch.lexicon import build_matcher, find_terms
from app.modules.resumes.schemas import DEFAULT_TITLES
from tests.conftest import seed_profile

JD = """Senior Machine Learning Engineer
We build fraud detection products.

Responsibilities:
- Design scalable ML pipelines and deploy models to production
- Mentor junior engineers

Requirements:
- 5+ years of experience in machine learning
- Strong Python skills
- Experience with k8s and AWS
- Master's degree in Computer Science
- Experience with Terraform

Nice to have:
- Experience with Go or Rust

About us: we are a fintech. Benefits include remote work.
"""


def _link_skill_evidence(c, exp_id: str, skill_name: str) -> None:
    skills = c.get("/api/v1/profile").json()["skills"]
    sid = next(s["id"] for s in skills if s["name"] == skill_name)
    c.patch(f"/api/v1/profile/skills/{sid}", json={"name": skill_name, "evidence_experience_ids": [exp_id]})


def test_lexicon_boundaries_and_aliases():
    m = build_matcher()
    assert find_terms("We use k8s, JS and Postgres.", m) == ["Kubernetes", "JavaScript", "PostgreSQL"]
    assert "Java" not in find_terms("Strong JavaScript skills", m)
    assert find_terms("React Native and C++ and .NET", m) == ["React Native", "C++", ".NET"]
    assert "Go" not in find_terms("you will go above and beyond", m)
    assert "Go" in find_terms("Experience with Go or Rust", m)


def test_analysis_extracts_structure():
    a = analyze_job_description(JD, "Senior Machine Learning Engineer")
    reqs = {r["text"]: r for r in a["requirements"]}
    assert a["seniority"] == "senior"
    assert reqs["5+ years of experience in machine learning"]["kind"] == "years"
    assert reqs["5+ years of experience in machine learning"]["years"] == 5
    assert reqs["Experience with k8s and AWS"]["terms"] == ["Kubernetes", "AWS"]
    assert reqs["Master's degree in Computer Science"]["degree"] == "master"
    assert reqs["Experience with Go or Rust"]["priority"] == "preferred"
    assert reqs["Strong Python skills"]["priority"] == "required"
    # title, intro and "About us" are not requirements; responsibilities are kept separately
    assert not any("fintech" in r["text"] or r["text"].startswith("Senior Machine") for r in a["requirements"])
    assert "Mentor junior engineers" in a["responsibilities"]


def test_match_supported_partial_gap_and_coverage(client):
    exp = seed_profile(client)
    client.patch(f"/api/v1/profile/experiences/{exp['id']}", json={
        "title": "Senior AI Engineer", "employer": "Alpha Data", "start_date": "2015-01", "is_current": True,
        "technologies": ["Python", "Kubernetes"],
        "bullets": [{"text": "Designed scalable ML pipelines on AWS serving 40+ production models."}],
    })
    client.post("/api/v1/profile/skills", json={"name": "Terraform"})  # claimed only, no evidence
    r = client.post("/api/v1/job-match/analyze", json={"jd_text": JD, "title": "Senior ML Engineer", "company": "Acme"})
    assert r.status_code == 201, r.text
    res = r.json()["result"]
    by = {q["text"]: q for q in res["requirements"]}
    assert by["Strong Python skills"]["status"] == "supported"
    assert by["Strong Python skills"]["evidence"][0]["kind"] in {"experience", "skill"}
    assert by["Experience with k8s and AWS"]["status"] == "supported"
    assert by["Experience with Terraform"]["status"] == "partial"  # listed skill without linked evidence
    assert by["Experience with Go or Rust"]["status"] == "gap"
    assert by["Master's degree in Computer Science"]["status"] == "supported"
    assert by["5+ years of experience in machine learning"]["status"] == "supported"
    # every supported/partial requirement cites at least one profile item
    for q in res["requirements"]:
        if q["status"] != "gap":
            assert q["evidence"], q
    cov = res["coverage"]
    expected = sum(c["weight"] * c["credit"] for c in cov["components"])
    assert cov["earned"] == expected
    assert cov["score"] == round(100 * cov["earned"] / cov["possible"])
    assert "not a prediction" in cov["label"]
    kw = {k["term"]: k["status"] for k in res["keywords"]}
    assert kw["Python"] == "evidenced" and kw["Terraform"] == "claimed" and kw["Rust"] == "missing"


def test_linked_skill_counts_as_evidence(client):
    exp = seed_profile(client)
    client.post("/api/v1/profile/skills", json={"name": "Terraform"})
    _link_skill_evidence(client, exp["id"], "Terraform")
    r = client.post("/api/v1/job-match/analyze", json={"jd_text": JD, "title": "ML Engineer"}).json()
    by = {q["text"]: q for q in r["result"]["requirements"]}
    assert by["Experience with Terraform"]["status"] == "supported"


def test_tailor_creates_new_resume_and_never_touches_career_dna(client):
    seed_profile(client)
    before = client.get("/api/v1/profile").json()
    a = client.post("/api/v1/job-match/analyze", json={"jd_text": JD, "title": "ML Engineer", "company": "Acme",
                                                       "country_code": "DE"}).json()
    suggestions = a["result"]["suggestions"]
    ids = {s["id"] for s in suggestions}
    assert "country_order" in ids and "skills_order" in ids
    t = client.post(f"/api/v1/job-match/{a['id']}/tailor", json={"accepted": ["country_order", "skills_order"]})
    assert t.status_code == 201, t.text
    rid = t.json()["resume_id"]
    assert set(t.json()["applied"]) == {"country_order", "skills_order"}
    resume = client.get(f"/api/v1/resumes/{rid}").json()
    assert resume["target_country"] == "DE" and resume["target_role"] == "ML Engineer"
    types = [s["type"] for s in resume["content"]["sections"]]
    assert types.index("education") < types.index("skills")  # German pack order
    skills = [i["title"] for i in next(s for s in resume["content"]["sections"] if s["type"] == "skills")["items"]]
    assert skills[0] in {"Python", "Machine Learning"}
    versions = client.get(f"/api/v1/resumes/{rid}/versions").json()
    assert versions[0]["source_type"] == "tailored"
    assert client.get("/api/v1/profile").json() == before
    assert client.get(f"/api/v1/job-match/{a['id']}").json()["resume_id"] == rid


def test_analyze_from_application_and_validation(client):
    seed_profile(client)
    app = client.post("/api/v1/applications", json={"company": "Acme", "role": "ML Engineer",
                                                    "job_description": JD}).json()
    r = client.post("/api/v1/job-match/analyze", json={"application_id": app["id"]})
    assert r.status_code == 201, r.text
    assert r.json()["company"] == "Acme" and r.json()["application_id"] == app["id"]
    short = client.post("/api/v1/job-match/analyze", json={"jd_text": "Python dev"})
    assert short.status_code == 400 and short.json()["error"]["code"] == "jd_too_short"


def test_job_match_isolation(client, other_client):
    seed_profile(client)
    a = client.post("/api/v1/job-match/analyze", json={"jd_text": JD}).json()
    app = client.post("/api/v1/applications", json={"company": "A", "role": "B", "job_description": JD}).json()
    assert other_client.get(f"/api/v1/job-match/{a['id']}").status_code == 404
    assert other_client.post(f"/api/v1/job-match/{a['id']}/tailor", json={}).status_code == 404
    assert other_client.delete(f"/api/v1/job-match/{a['id']}").status_code == 404
    assert other_client.post("/api/v1/job-match/analyze", json={"application_id": app["id"]}).status_code == 404
    assert other_client.get("/api/v1/job-match").json() == []
    assert client.delete(f"/api/v1/job-match/{a['id']}").status_code == 204


def test_country_packs_are_complete(client):
    known = set(DEFAULT_TITLES)
    codes = [p["code"] for p in COUNTRY_PACKS]
    assert codes == ["US", "GB", "CA", "AE", "DE", "NL", "AU", "IN", "SA",
                     "QA", "KW", "BH", "OM", "FR", "IE", "ES", "IT", "CH", "SE"]
    for p in COUNTRY_PACKS:
        # Quality checks look these two rules up by key.
        assert {"photo", "personal_details"} <= {r["key"] for r in p["rules"]}
    for p in COUNTRY_PACKS:
        assert p["paper"] in {"A4", "Letter"} and p["spelling"] in {"en-US", "en-GB"}
        assert set(p["section_order"]) <= known
        assert p["rules"]
        for rule in p["rules"]:
            assert rule["source"] and rule["reviewed_on"] and rule["guidance"]
    assert client.get("/api/v1/countries").status_code == 200
    assert client.get("/api/v1/countries/de").json()["doc_label"] == "CV (Lebenslauf)"
    assert client.get("/api/v1/countries/XX").status_code == 404
