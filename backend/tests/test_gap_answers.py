"""Job Match "Do you have this experience?" answers, resume-only answers, the tailored resume's own coverage,
skill aliases, removing things and the job posting link."""
from __future__ import annotations

import json

from app.core.database import SessionLocal
from app.modules.audit.models import AuditLog
from app.modules.jobmatch.answers import ANSWER_NOTE, styled
from app.modules.jobmatch.lexicon import build_matcher, find_terms
from tests.conftest import make_client, seed_profile
from tests.test_ai import _ready, llm  # noqa: F401  (pytest fixture)
from tests.test_jobmatch import JD

EXTRA = "- Hands-on experience with Azure AI Foundry, Semantic Kernel and Haskell\n"


def _jd(extra: str = EXTRA) -> str:
    return JD.replace("Nice to have:", extra + "\nNice to have:")


def _analyze(c, extra: str = EXTRA, **kw) -> dict:
    r = c.post("/api/v1/job-match/analyze", json={"jd_text": _jd(extra), "title": "AI Engineer", **kw})
    assert r.status_code == 201, r.text
    return r.json()


def _q(a: dict) -> dict[str, dict]:
    return {q["requirement"]: q for q in a["questions"]}


def _profile(c) -> dict:
    return c.get("/api/v1/profile").json()


def _skills(c) -> list[str]:
    return [s["name"] for s in _profile(c)["skills"]]


def _answer(c, a: dict, answers: dict, **kw):
    return c.post(f"/api/v1/job-match/{a['id']}/answers", json={"answers": answers, **kw})


def _items(resume: dict, section: str) -> list[dict]:
    return next(s for s in resume["content"]["sections"] if s["type"] == section)["items"]


def _text(resume: dict) -> str:
    out = []
    for s in resume["content"]["sections"]:
        out.append(s.get("text", ""))
        for it in s.get("items", []):
            out += [it["title"], it["subtitle"], it["text"], *it["bullets"], *it["technologies"]]
    return "\n".join(out)


def _snapshot(c) -> dict:
    p = _profile(c)
    return {k: p[k] for k in ("experiences", "projects", "skills", "languages")}


# ---------------------------------------------------------------- questions and profile answers
def test_questions_cover_missing_skills_and_yes_answers_become_profile_evidence(client):
    exp = seed_profile(client)
    a = _analyze(client)
    q = _q(a)
    assert {"Azure AI Foundry", "Semantic Kernel", "Haskell"} <= set(q)
    assert q["Azure AI Foundry"]["question"] == "Have you worked with Azure AI Foundry?"
    assert q["Azure AI Foundry"]["importance"] == "required" and q["Azure AI Foundry"]["status"] == "gap"
    assert "Azure AI Foundry" in q["Azure AI Foundry"]["context"]
    assert {"value": f"exp:{exp['id']}", "label": "Senior AI Engineer — Alpha Data"} in a["places"]
    before = a["coverage"]

    r = _answer(client, a, {
        q["Azure AI Foundry"]["key"]: {"answer": "yes", "where": f"exp:{exp['id']}",
                                       "detail": "built a support assistant on it\x07 for   3 teams"},
        q["Semantic Kernel"]["key"]: {"answer": "yes", "where": "skills", "detail": "ignored without a role"},
        q["Haskell"]["key"]: {"answer": "no"},
    })
    assert r.status_code == 200, r.text
    out = r.json()
    assert "Saved 2 “yes” answers to your Career DNA (1 new achievement)" in out["message"]
    assert "1 marked as not your experience" in out["message"] and "Coverage" in out["message"]

    prof = _profile(client)
    names = [s["name"] for s in prof["skills"]]
    assert "Azure AI Foundry" in names and "Semantic Kernel" in names and "Haskell" not in names
    role = next(e for e in prof["experiences"] if e["id"] == exp["id"])
    assert "Azure AI Foundry" in role["technologies"]
    added = [b for b in role["bullets"] if b["evidence_note"] == ANSWER_NOTE]
    # Control characters and extra spaces removed; the role's bullets end with a full stop, so this one does too.
    assert [b["text"] for b in added] == ["Built a support assistant on it for 3 teams."]
    foundry = next(s for s in prof["skills"] if s["name"] == "Azure AI Foundry")
    assert foundry["evidence_experience_ids"] == [exp["id"]]

    # The match is re-run: the answered skill is now supported, the "no" stays a gap and is remembered.
    after = out["analysis"]
    assert out["coverage_after"] > before == out["coverage_before"]
    term = {t: s for r_ in after["result"]["requirements"] for t, s in r_["term_status"].items()}
    assert term["Azure AI Foundry"] == "supported" and term["Haskell"] == "gap"
    again = _q(after)
    assert "Azure AI Foundry" not in again and again["Haskell"]["previous"] == "no"
    assert client.get(f"/api/v1/job-match/{a['id']}").json()["questions"] == after["questions"]

    # A tailored resume now includes the newly evidenced skill, never the declined one.
    t = client.post(f"/api/v1/job-match/{a['id']}/tailor", json={"accepted": []}).json()
    text = _text(client.get(f"/api/v1/resumes/{t['resume_id']}").json())
    assert "Azure AI Foundry" in text and "Built a support assistant on it for 3 teams." in text
    assert "Haskell" not in text
    with SessionLocal() as db:
        assert db.query(AuditLog).filter_by(action="jobmatch.answered").count() == 1


def test_answers_cannot_touch_other_users_records_or_add_unasked_skills(client, other_client):
    other_exp = seed_profile(other_client)
    other_before = _snapshot(other_client)
    seed_profile(client)
    a = _analyze(client)
    q = _q(a)["Haskell"]
    r = _answer(client, a, {q["key"]: {"answer": "yes", "where": f"exp:{other_exp['id']}", "detail": "elsewhere"},
                            "deadbeef00": {"answer": "yes"}})
    assert r.status_code == 200, r.text
    assert _snapshot(other_client) == other_before
    assert _skills(client).count("Haskell") == 1  # falls back to the skills list
    assert "deadbeef00" not in r.text
    # Someone else's analysis is not reachable; nothing selected is an error, not a silent success.
    assert _answer(other_client, a, {q["key"]: {"answer": "no"}}).status_code == 404
    assert _answer(client, a, {}).json()["error"]["code"] == "no_answers"
    bad = _answer(client, a, {q["key"]: {"answer": "maybe"}})
    assert bad.status_code == 422


def test_user_can_add_their_own_item_to_a_project_and_refresh_picks_it_up(client):
    seed_profile(client)
    proj = _profile(client)["projects"][0]
    a = _analyze(client, "- Familiarity with Microsoft Purview\n")
    r = _answer(client, a, {}, custom={"skill": "microsoft purview", "where": f"proj:{proj['id']}",
                                        "detail": "applied sensitivity labels to the knowledge base"})
    assert r.status_code == 200, r.text
    assert "Microsoft Purview" in _skills(client)  # the vocabulary's spelling
    p = next(x for x in _profile(client)["projects"] if x["id"] == proj["id"])
    assert p["description"].endswith("\nApplied sensitivity labels to the knowledge base.")
    assert "Microsoft Purview" in p["technologies"]
    term = {t: s for r_ in r.json()["analysis"]["result"]["requirements"] for t, s in r_["term_status"].items()}
    assert term["Microsoft Purview"] == "supported"


def test_languages_and_soft_skills_get_fitting_questions(client):
    seed_profile(client)
    a = _analyze(client, "- Fluent Japanese and strong stakeholder management\n")
    q = _q(a)
    assert q["Japanese"]["question"] == "Do you speak Japanese at a working level?"
    assert q["Stakeholder Management"]["question"] == \
        "Can you point to a role or project where you showed stakeholder management?"
    r = _answer(client, a, {q["Japanese"]["key"]: {"answer": "yes", "detail": "Native"}})
    assert r.status_code == 200, r.text
    langs = {lg["name"]: lg["proficiency"] for lg in _profile(client)["languages"]}
    assert langs == {"Japanese": "Native"}
    assert "Japanese" not in _skills(client)
    assert "Japanese" not in _q(r.json()["analysis"])  # a language in Languages is evidence


def test_listed_skills_get_optional_make_it_stronger_questions(client):
    exp = seed_profile(client)
    a = _analyze(client)
    q = _q(a)["AWS"]  # in the Skills list, but not shown in a role or project
    assert q["strengthen"] is True and q["previous"] is None
    assert q["question"] == "AWS is in your Skills list. Did you use it in one of your roles or projects?"
    r = _answer(client, a, {q["key"]: {"answer": "yes", "where": f"exp:{exp['id']}"}})
    assert r.status_code == 200, r.text
    assert _skills(client).count("AWS") == 1
    aws = next(s for s in _profile(client)["skills"] if s["name"] == "AWS")
    assert aws["evidence_experience_ids"] == [exp["id"]]
    assert "AWS" not in _q(r.json()["analysis"])


def test_added_bullets_follow_the_style_of_the_role():
    assert styled("built an assistant", ["Led a team", "Shipped a product.", "Ran workshops"]) == "Built an assistant"
    assert styled("built an assistant.", ["Led a team", "Ran workshops"]) == "Built an assistant"
    assert styled("built an assistant", ["Led a team.", "Ran workshops."]) == "Built an assistant."
    assert styled("built an assistant", []) == "Built an assistant."


# ---------------------------------------------------------------- answers for one tailored resume only
def test_answers_can_go_to_one_tailored_resume_without_touching_the_profile(client):
    exp = seed_profile(client)
    a = _analyze(client, EXTRA + "- Japanese is a plus\n")
    q = _q(a)
    before = _snapshot(client)
    r = _answer(client, a, {
        q["Azure AI Foundry"]["key"]: {"answer": "yes", "where": f"exp:{exp['id']}",
                                       "detail": "built a support assistant on Azure AI Foundry"},
        q["Japanese"]["key"]: {"answer": "yes", "detail": "Conversational"},
        q["Semantic Kernel"]["key"]: {"answer": "no"},
    }, save_to="resume", custom={"skill": "Prompt Flow", "where": "skills"})
    assert r.status_code == 200, r.text
    out = r.json()
    assert "not to your Career DNA" in out["message"] and out["coverage_after"] > out["coverage_before"]

    # Career DNA and the stored coverage are untouched; the answers are kept with the analysis.
    assert _snapshot(client) == before
    detail = client.get(f"/api/v1/job-match/{a['id']}").json()
    assert detail["coverage"] == a["coverage"]
    assert [x["requirement"] for x in detail["resume_answers"]] == ["Azure AI Foundry", "Japanese", "Prompt Flow"]
    qd = _q(detail)
    assert qd["Azure AI Foundry"]["previous"] == "resume" and qd["Semantic Kernel"]["previous"] == "no"

    # The tailored resume contains them (achievement styled like the role's bullets); the profile still doesn't.
    t = client.post(f"/api/v1/job-match/{a['id']}/tailor", json={"title": "With answers", "use_answers": True})
    assert t.status_code == 201, t.text
    assert t.json()["answers_used"] == 3
    resume = client.get(f"/api/v1/resumes/{t.json()['resume_id']}").json()
    text = _text(resume)
    assert "Built a support assistant on Azure AI Foundry." in text
    assert "Prompt Flow" in text and "Japanese" in text and "Semantic Kernel" not in text
    assert {"Japanese": "Conversational"}.items() <= {i["title"]: i["subtitle"] for i in _items(resume, "languages")}.items()
    assert _snapshot(client) == before

    # Without the option they are left out.
    plain = client.post(f"/api/v1/job-match/{a['id']}/tailor", json={"title": "Without", "use_answers": False}).json()
    assert "Azure AI Foundry" not in _text(client.get(f"/api/v1/resumes/{plain['resume_id']}").json())

    # Saving the same answer to Career DNA later moves it out of the resume-only list.
    r = _answer(client, a, {q["Azure AI Foundry"]["key"]: {"answer": "yes", "where": "skills"}})
    assert "Azure AI Foundry" in _skills(client)
    assert "Azure AI Foundry" not in [x["requirement"] for x in r.json()["analysis"]["resume_answers"]]


def test_refresh_from_profile_keeps_resume_only_answers(client):
    exp = seed_profile(client)
    a = _analyze(client)
    q = _q(a)["Azure AI Foundry"]
    _answer(client, a, {q["key"]: {"answer": "yes", "where": f"exp:{exp['id']}", "detail": "built a support assistant"}},
            save_to="resume")
    rid = client.post(f"/api/v1/job-match/{a['id']}/tailor", json={"title": "R"}).json()["resume_id"]
    assert "Built a support assistant." in _text(client.get(f"/api/v1/resumes/{rid}").json())
    client.post("/api/v1/profile/skills", json={"name": "Docker"})  # something new in Career DNA
    lock = client.get(f"/api/v1/resumes/{rid}").json()["lock_version"]
    r = client.post(f"/api/v1/resumes/{rid}/refresh-from-profile", json={"lock_version": lock})
    assert r.status_code == 200, r.text
    text = _text(r.json())
    assert "Built a support assistant." in text and "Azure AI Foundry" in text and "Docker" in text
    assert "Azure AI Foundry" not in _skills(client)
    # A duplicate keeps them too.
    dup = client.post(f"/api/v1/resumes/{rid}/duplicate", json={}).json()
    lock = dup["lock_version"]
    again = client.post(f"/api/v1/resumes/{dup['id']}/refresh-from-profile", json={"lock_version": lock}).json()
    assert "Built a support assistant." in _text(again)


def _role_bullets(resume: dict, exp_id: str) -> list[str]:
    return next(i for i in _items(resume, "experience") if i["source_id"] == exp_id)["bullets"]


def test_answer_bullets_stay_last_when_bullets_are_ordered_by_relevance(client):
    exp = seed_profile(client)
    proj = _profile(client)["projects"][0]
    a = _analyze(client)
    q = _q(a)
    _answer(client, a, {
        q["Azure AI Foundry"]["key"]: {"answer": "yes", "where": f"exp:{exp['id']}",
                                       "detail": "Built an Azure AI Foundry assistant with Python and ML pipelines on AWS"},
        q["Semantic Kernel"]["key"]: {"answer": "yes", "where": f"proj:{proj['id']}",
                                      "detail": "Added Semantic Kernel plugins with Python"},
    })
    a = client.get(f"/api/v1/job-match/{a['id']}").json()
    reorder = [s["id"] for s in a["result"]["suggestions"] if s["kind"] == "reorder_bullets"]
    assert reorder, a["result"]["suggestions"]
    assert any("Azure AI Foundry assistant" in r["text"] for r in a["result"]["recommended_achievements"])
    rid = client.post(f"/api/v1/job-match/{a['id']}/tailor", json={"accepted": reorder}).json()["resume_id"]
    resume = client.get(f"/api/v1/resumes/{rid}").json()
    role = _role_bullets(resume, exp["id"])
    assert len(role) > 1 and "Azure AI Foundry assistant" in role[-1]
    project = next(i for i in _items(resume, "projects") if i["source_id"] == proj["id"])
    assert project["text"].endswith("Added Semantic Kernel plugins with Python.")


def test_resume_only_answer_bullets_stay_last_too(client):
    exp = seed_profile(client)
    a = _analyze(client)
    q = _q(a)["Azure AI Foundry"]
    _answer(client, a, {q["key"]: {"answer": "yes", "where": f"exp:{exp['id']}",
                                   "detail": "Built an Azure AI Foundry assistant with Python and ML pipelines"}},
            save_to="resume")
    reorder = [s["id"] for s in a["result"]["suggestions"] if s["kind"] == "reorder_bullets"]
    rid = client.post(f"/api/v1/job-match/{a['id']}/tailor", json={"accepted": reorder}).json()["resume_id"]
    assert "Azure AI Foundry assistant" in _role_bullets(client.get(f"/api/v1/resumes/{rid}").json(), exp["id"])[-1]


# ---------------------------------------------------------------- the tailored resume's own coverage
def test_tailored_resume_shows_how_much_of_the_job_it_matches(client):
    seed_profile(client)
    a = _analyze(client)
    t = client.post(f"/api/v1/job-match/{a['id']}/tailor", json={"title": "Scored"}).json()
    assert isinstance(t["coverage"], int) and t["profile_coverage"] == a["coverage"]
    resume = client.get(f"/api/v1/resumes/{t['resume_id']}").json()
    assert resume["job_analysis_id"] == a["id"]
    assert resume["job_match"]["coverage"] == t["coverage"] > 0
    assert resume["job_match"]["analysis_id"] == a["id"]

    # The number follows the edits: hiding everything drops it.
    content = resume["content"]
    for s in content["sections"]:
        s["visible"] = False
    r = client.patch(f"/api/v1/resumes/{resume['id']}", json={"lock_version": resume["lock_version"], "content": content})
    assert r.status_code == 200, r.text
    assert r.json()["job_match"]["coverage"] < t["coverage"]

    # The Quality Lab shows this version's coverage when compared with the job.
    checks = client.get(f"/api/v1/resumes/{resume['id']}/quality?job_analysis_id={a['id']}").json()["checks"]
    cov = next(c for c in checks if c["key"] == "job_coverage")
    assert "this version shows" in cov["title"]

    # A resume that isn't for a job has no match number.
    plain = client.post("/api/v1/resumes", json={"title": "Plain"}).json()
    assert client.get(f"/api/v1/resumes/{plain['id']}").json()["job_match"] is None

    # Deleting the analysis keeps the resume and clears its link.
    assert client.delete(f"/api/v1/job-match/{a['id']}").status_code == 204
    kept = client.get(f"/api/v1/resumes/{resume['id']}").json()
    assert kept["job_analysis_id"] is None and kept["job_match"] is None


# ---------------------------------------------------------------- vocabulary
def test_the_users_own_skill_aliases_and_tools_are_found_in_job_ads(client):
    exp = seed_profile(client)
    extra = "- Experience with Zorblax Studio and the Quuxify toolkit\n- Quantum Basket Weaving is a plus\n"
    a = _analyze(client, extra)
    assert "Zorblax Studio" not in _q(a)  # unknown to the vocabulary at first

    s = client.post("/api/v1/profile/skills", json={"name": "Frobnicator Pro", "aliases": "Zorblax Studio,  ZBS, zbs"})
    assert s.status_code == 201, s.text
    assert s.json()["aliases"] == "Zorblax Studio, ZBS"
    client.patch(f"/api/v1/profile/experiences/{exp['id']}", json={
        "title": "Senior AI Engineer", "employer": "Alpha Data", "start_date": "2019-01", "is_current": True,
        "technologies": ["Python", "Quuxify"], "bullets": [{"text": "Lead AI projects for enterprise solutions."}]})

    a = client.post(f"/api/v1/job-match/{a['id']}/refresh").json()
    req = next(r for r in a["result"]["requirements"] if "Zorblax" in r["text"])
    assert req["term_status"] == {"Frobnicator Pro": "partial", "Quuxify": "supported"}
    assert req["priority"] == "required"
    assert _q(a)["Frobnicator Pro"]["strengthen"] is True  # listed only: "make it stronger"
    assert not any("Quantum Basket Weaving" in t for r in a["result"]["requirements"] for t in r["terms"])
    # Profile exports carry the aliases.
    assert client.get("/api/v1/profile/export").json()["skills"][-1]["aliases"] == "Zorblax Studio, ZBS"


def test_vocabulary_knows_more_of_what_ads_ask_for():
    m = build_matcher()
    found = find_terms("Azure AI Foundry, Semantic Kernel, agentic AI, fluent Japanese and Polish. "
                       "Please polish your CV.", m)
    assert found == ["Azure AI Foundry", "Semantic Kernel", "AI Agents", "Japanese", "Polish"]
    assert "Workday" not in find_terms("a normal workday", m)


# ---------------------------------------------------------------- removing things and the job posting link
def test_skills_and_languages_can_be_removed_one_by_one_or_together(client, other_client):
    seed_profile(other_client)
    theirs = _profile(other_client)["skills"][0]["id"]
    seed_profile(client)
    skills = _profile(client)["skills"]
    assert client.delete(f"/api/v1/profile/skills/{skills[0]['id']}").status_code == 204
    mine = [s["id"] for s in skills[1:4]]
    r = client.post("/api/v1/profile/skills/delete-selected", json={"ids": [*mine, theirs]})
    assert r.status_code == 200 and r.json() == {"removed": 3}
    assert len(_profile(client)["skills"]) == len(skills) - 4
    assert theirs in [s["id"] for s in _profile(other_client)["skills"]]
    lang = client.post("/api/v1/profile/languages", json={"name": "Arabic"}).json()
    assert client.post("/api/v1/profile/languages/delete-selected", json={"ids": [lang["id"]]}).json() == {"removed": 1}
    assert _profile(client)["languages"] == []
    assert client.delete(f"/api/v1/profile/skills/{theirs}").status_code == 404
    assert client.post("/api/v1/profile/skills/delete-selected", json={"ids": []}).status_code == 422
    # Only skills and languages have bulk removal.
    assert client.post("/api/v1/profile/experiences/delete-selected", json={"ids": [theirs]}).status_code in (404, 405)
    with SessionLocal() as db:
        assert db.query(AuditLog).filter_by(action="profile.items_deleted").count() == 2


def test_job_posting_link_is_kept_and_only_web_links_are_accepted(client):
    seed_profile(client)
    url = "https://jobs.example.com/ai-engineer?id=7&ref=x"
    a = _analyze(client, source_url=url)
    assert a["source_url"] == url
    assert client.get("/api/v1/job-match").json()[0]["source_url"] == url
    app_ = client.post("/api/v1/applications", json={"company": "Acme", "role": "AI Engineer", "job_description": JD}).json()
    client.post("/api/v1/job-match/analyze", json={"application_id": app_["id"], "source_url": url})
    pack = client.get(f"/api/v1/applications/{app_['id']}/pack").json()
    assert pack["analyses"][0]["source_url"] == url
    for bad in ("javascript:alert(1)", "data:text/html,x", "ftp://x.example.com"):
        r = client.post("/api/v1/job-match/analyze", json={"jd_text": JD, "source_url": bad})
        assert r.status_code == 422, bad
    assert len(client.get("/api/v1/job-match").json()) == 2


def test_other_users_cannot_answer_or_draft(client):
    seed_profile(client)
    a = _analyze(client)
    mallory = make_client("mallory@example.com", "Mallory")
    key = _q(a)["Haskell"]["key"]
    assert _answer(mallory, a, {key: {"answer": "yes"}}).status_code == 404
    r = mallory.post("/api/v1/ai/preview/gap_bullet", json={"job_analysis_id": a["id"], "question_key": key,
                                                            "where": "skills"})
    assert r.status_code == 404


# ---------------------------------------------------------------- "Write it with AI"
def test_ai_drafts_an_answer_bullet_in_the_roles_style_and_drops_invented_facts(client, llm):  # noqa: F811
    exp = seed_profile(client)
    a = _analyze(client)
    key = _q(a)["Azure AI Foundry"]["key"]
    _ready(client)
    body = {"job_analysis_id": a["id"], "question_key": key, "where": f"exp:{exp['id']}",
            "draft": "built a support assistant on Azure AI Foundry"}

    # A place must be a role or project, and the question must be one this analysis actually asks.
    for bad, code in (({**body, "where": "skills"}, "choose_place"), ({**body, "question_key": "deadbeef00"},
                      "unknown_question"), ({**body, "job_analysis_id": None}, "missing_job_analysis")):
        r = client.post("/api/v1/ai/preview/gap_bullet", json=bad)
        assert r.status_code in (400, 422) and r.json()["error"]["code"] == code, r.text

    prev = client.post("/api/v1/ai/preview/gap_bullet", json=body)
    assert prev.status_code == 200, prev.text
    dumped = json.dumps(prev.json()["data"])
    assert "Azure AI Foundry" in dumped and "Designed scalable ML pipelines." in dumped
    assert "built a support assistant" in dumped and "alex@example.com" not in dumped

    llm.reply({"suggestions": [
        {"text": "built a support assistant on Azure AI Foundry used by enterprise teams", "rationale": "Your draft"},
        {"text": "Cut support costs by 45% with an Azure AI Foundry assistant", "rationale": "Adds impact"},
        {"text": "Built an Azure AI Foundry assistant with Kubernetes and Terraform", "rationale": "Tools"},
    ], "ask_user": ["How many teams used it?"]})
    res = client.post("/api/v1/ai/actions/gap_bullet", json=body)
    assert res.status_code == 200, res.text
    out = res.json()["result"]
    assert out["requirement"] == "Azure AI Foundry" and out["target"] == "Senior AI Engineer · Alpha Data"
    # Kept text follows the role's style (capital letter, full stop); invented numbers and tools are dropped.
    assert [s["text"] for s in out["suggestions"]] == [
        "Built a support assistant on Azure AI Foundry used by enterprise teams."]
    assert out["removed"] == 2 and out["removed_reasons"] and out["ask_user"] == ["How many teams used it?"]
    # Nothing is saved until the user answers the question themselves.
    assert "Azure AI Foundry" not in _skills(client)
