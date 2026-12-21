"""Small concurrent load test for a running Roleprint instance.

    python scripts/loadtest.py --base http://localhost:8000 --email demo@example.com --password ... \
        --workers 8 --seconds 60

Each worker signs in once (the login rate limit allows ~10 sign-ins per minute per IP) and then loops over
a realistic read-heavy mix, with an occasional PDF export (exports are rate limited per user). Prints
throughput, error rate and latency percentiles per endpoint. Run it against a staging copy, not production.
"""
from __future__ import annotations

import argparse
import random
import statistics
import threading
import time
from collections import defaultdict

import httpx

MIX = [("GET", "/api/v1/dashboard", 3), ("GET", "/api/v1/profile", 3), ("GET", "/api/v1/resumes", 3),
       ("GET", "/api/v1/resumes/{rid}", 4), ("GET", "/api/v1/resumes/{rid}/quality", 2),
       ("GET", "/api/v1/resumes/{rid}/plain-text", 2), ("GET", "/api/v1/applications", 2),
       ("GET", "/api/v1/templates", 1), ("POST", "/api/v1/resumes/{rid}/export", 0.2)]


def worker(args, stop: float, results, errors, lock):
    with httpx.Client(base_url=args.base, timeout=60) as c:
        r = c.post("/api/v1/auth/login", json={"email": args.email, "password": args.password})
        r.raise_for_status()
        csrf = r.json()["csrf_token"]
        resumes = c.get("/api/v1/resumes").json()
        rid = resumes[0]["id"] if resumes else None
        weights = [w for *_, w in MIX]
        while time.time() < stop:
            method, path, _ = random.choices(MIX, weights)[0]
            if "{rid}" in path and not rid:
                continue
            url = path.format(rid=rid)
            t = time.perf_counter()
            try:
                if method == "GET":
                    resp = c.get(url)
                else:
                    resp = c.post(url, json={"format": "pdf"}, headers={"X-CSRF-Token": csrf})
                ok = resp.status_code < 400 or resp.status_code == 429
            except httpx.HTTPError:
                ok = False
            took = time.perf_counter() - t
            with lock:
                results[f"{method} {path}"].append(took)
                if not ok:
                    errors[f"{method} {path}"] += 1


def pct(values, p):
    v = sorted(values)
    return v[min(len(v) - 1, int(len(v) * p))] * 1000 if v else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--email", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--seconds", type=int, default=30)
    args = ap.parse_args()
    results, errors, lock = defaultdict(list), defaultdict(int), threading.Lock()
    stop = time.time() + args.seconds
    threads = [threading.Thread(target=worker, args=(args, stop, results, errors, lock)) for _ in range(args.workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    total = sum(len(v) for v in results.values())
    errs = sum(errors.values())
    print(f"{total} requests in {args.seconds}s with {args.workers} workers = {total / args.seconds:.1f} req/s, "
          f"errors {errs} ({100 * errs / max(total, 1):.2f}%)")
    print(f"{'endpoint':48} {'n':>6} {'p50 ms':>8} {'p95 ms':>8} {'p99 ms':>8} {'mean':>8}")
    for k in sorted(results):
        v = results[k]
        print(f"{k:48} {len(v):6d} {pct(v, .5):8.0f} {pct(v, .95):8.0f} {pct(v, .99):8.0f} "
              f"{statistics.mean(v) * 1000:8.0f}")


if __name__ == "__main__":
    main()
