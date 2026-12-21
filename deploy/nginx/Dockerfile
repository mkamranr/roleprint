# syntax=docker/dockerfile:1.7
# ---------- build the React frontend ----------
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---------- serve static files and proxy the API (runs as non-root on :8080) ----------
FROM nginxinc/nginx-unprivileged:alpine-slim
# Apply Alpine security updates released after the base image was built.
USER root
RUN apk upgrade --no-cache
USER 101
COPY deploy/nginx/default.conf /etc/nginx/conf.d/default.conf
COPY --from=web /web/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD wget -qO- http://127.0.0.1:8080/nginx-health || exit 1
