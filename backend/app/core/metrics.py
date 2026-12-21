"""In-process Prometheus-style metrics (text exposition format), with low-cardinality labels only."""
from __future__ import annotations

import threading
import time

_BUCKETS = (0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0)
_lock = threading.Lock()
_requests: dict[tuple[str, str, str], int] = {}
_latency: dict[tuple[str, str], list[float]] = {}  # (method, route) -> [bucket counts..., sum, count]
_started = time.time()


def observe(method: str, route: str, status: int, seconds: float) -> None:
    klass = f"{status // 100}xx"
    with _lock:
        _requests[(method, route, klass)] = _requests.get((method, route, klass), 0) + 1
        h = _latency.setdefault((method, route), [0.0] * (len(_BUCKETS) + 2))
        for i, b in enumerate(_BUCKETS):
            if seconds <= b:
                h[i] += 1
        h[-2] += seconds
        h[-1] += 1


def render() -> str:
    out = ["# HELP roleprint_up 1 if the API process is running.", "# TYPE roleprint_up gauge", "roleprint_up 1",
           "# TYPE roleprint_process_start_time_seconds gauge", f"roleprint_process_start_time_seconds {_started:.0f}",
           "# HELP roleprint_http_requests_total HTTP requests by route template and status class.",
           "# TYPE roleprint_http_requests_total counter"]
    with _lock:
        for (m, r, k), n in sorted(_requests.items()):
            out.append(f'roleprint_http_requests_total{{method="{m}",route="{r}",status="{k}"}} {n}')
        out += ["# HELP roleprint_http_request_duration_seconds Request latency.",
                "# TYPE roleprint_http_request_duration_seconds histogram"]
        for (m, r), h in sorted(_latency.items()):
            for i, b in enumerate(_BUCKETS):
                out.append(f'roleprint_http_request_duration_seconds_bucket{{method="{m}",route="{r}",le="{b}"}} {int(h[i])}')
            out.append(f'roleprint_http_request_duration_seconds_bucket{{method="{m}",route="{r}",le="+Inf"}} {int(h[-1])}')
            out.append(f'roleprint_http_request_duration_seconds_sum{{method="{m}",route="{r}"}} {h[-2]:.4f}')
            out.append(f'roleprint_http_request_duration_seconds_count{{method="{m}",route="{r}"}} {int(h[-1])}')
    return "\n".join(out) + "\n"


def reset() -> None:
    with _lock:
        _requests.clear()
        _latency.clear()
