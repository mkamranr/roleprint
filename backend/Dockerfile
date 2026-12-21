# syntax=docker/dockerfile:1.7
# ---------- build stage: resolve and install Python dependencies into a venv ----------
FROM python:3.12-slim-bookworm AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /build
COPY requirements.txt .
RUN pip install --upgrade pip "setuptools>=78.1.1" && pip install -r requirements.txt
# pip is not needed at runtime; removing it keeps the image smaller and drops its vendored code.
RUN python -m pip uninstall -y pip

# ---------- runtime stage ----------
FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    APP_ENV=production \
    STORAGE_ROOT=/app/data \
    WEB_CONCURRENCY=2

# Metric-compatible fonts so PDF output is consistent across hosts.
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-liberation fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --system --gid 10001 roleprint \
    && useradd --system --uid 10001 --gid roleprint --home-dir /app --shell /usr/sbin/nologin roleprint

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app
COPY --chown=roleprint:roleprint alembic.ini ./
COPY --chown=roleprint:roleprint migrations ./migrations
COPY --chown=roleprint:roleprint app ./app

RUN mkdir -p /app/data && chown -R roleprint:roleprint /app/data
VOLUME ["/app/data"]

USER roleprint
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=4)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
