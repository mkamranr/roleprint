"""Background worker entry point (``python -m app.workers.run``).

Iteration 1 performs all work synchronously in the API, so this worker only
idles and reports its status. It exists so the Compose ``full`` profile is
runnable; queue consumers (imports, AI jobs, retention sweeps) plug in here.
"""
from __future__ import annotations

import logging
import signal
import time

from app.core.config import get_settings
from app.core.logging import configure_logging

log = logging.getLogger("roleprint.worker")
_running = True


def _stop(*_: object) -> None:
    global _running
    _running = False


def main() -> None:
    settings = get_settings()
    configure_logging(settings.is_production)
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    if not settings.queue_enabled:
        log.info("QUEUE_ENABLED=false; worker idle (no queued job types in this release)")
    else:
        log.info("Worker started; no queued job types are registered in this release")
    while _running:
        time.sleep(5)
    log.info("Worker stopped")


if __name__ == "__main__":
    main()
