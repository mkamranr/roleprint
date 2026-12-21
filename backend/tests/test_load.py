"""Document-size limits: very large resumes still export quickly and validate; oversize content is refused."""
from __future__ import annotations

import time

from tests.conftest import seed_profile

WORDS = ("Designed delivered optimized migrated automated reduced improved launched scaled mentored "
         "analysed integrated secured monitored documented").split()


def _bullet(i: int, j: int) -> str:
    words = [WORDS[(i * 7 + j * 3 + k) % len(WORDS)] for k in range(38)]
    return f"{' '.join(words).capitalize()} across {i + 1} programmes, cutting cycle time by {10 + j}%."


def test_very_large_resume_exports_within_budget(client):
    seed_profile(client)
    r = client.post("/api/v1/resumes", json={"title": "Huge"}).json()
    content = r["content"]
    exp = next(s for s in content["sections"] if s["type"] == "experience")
    base = exp["items"][0]
    exp["items"] = [base | {"id": f"x{i}", "title": f"Engineer {i}", "subtitle": f"Company {i}",
                            "bullets": [_bullet(i, j) for j in range(10)]} for i in range(40)]
    up = client.patch(f"/api/v1/resumes/{r['id']}", json={"lock_version": r["lock_version"], "content": content})
    assert up.status_code == 200, up.text
    for fmt, budget in (("pdf", 20.0), ("docx", 20.0)):
        t = time.perf_counter()
        ex = client.post(f"/api/v1/resumes/{r['id']}/export", json={"format": fmt})
        took = time.perf_counter() - t
        assert ex.status_code == 201, ex.text
        body = ex.json()
        assert body["validation"]["passed"], body["validation"]
        assert took < budget, f"{fmt} export took {took:.1f}s"
        assert body["size_bytes"] < 3_000_000
    plain = client.get(f"/api/v1/resumes/{r['id']}/plain-text")
    assert plain.status_code == 200 and "Engineer 39" in plain.text


def test_oversize_content_is_rejected_not_truncated_silently(client):
    seed_profile(client)
    r = client.post("/api/v1/resumes", json={"title": "Too big"}).json()
    content = r["content"]
    exp = next(s for s in content["sections"] if s["type"] == "experience")
    exp["items"] = [exp["items"][0] | {"id": f"y{i}"} for i in range(101)]  # limit is 100 per section
    res = client.patch(f"/api/v1/resumes/{r['id']}", json={"lock_version": r["lock_version"], "content": content})
    assert res.status_code == 422
    big = client.patch(f"/api/v1/resumes/{r['id']}", json={"lock_version": r["lock_version"], "title": "x" * 5000})
    assert big.status_code == 422
