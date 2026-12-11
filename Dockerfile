FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    FRONTEND_DIST=/app/frontend/dist \
    DRAFT_DB=/app/data/draft.db \
    PORT=10000
ENV DRAFT_COOKIE_SECURE=true
WORKDIR /app
COPY backend/requirements.lock.txt /app/backend/requirements.lock.txt
RUN pip install -r /app/backend/requirements.lock.txt \
    && groupadd --gid 10001 draft \
    && useradd --uid 10001 --gid draft --create-home draft \
    && mkdir -p /app/data \
    && chown draft:draft /app/data
COPY --chown=draft:draft backend/app /app/backend/app
COPY --chown=draft:draft backend/data /app/backend/data
COPY --from=frontend --chown=draft:draft /build/dist /app/frontend/dist
USER draft
EXPOSE 10000
CMD ["sh", "-c", "exec uvicorn app.main:app --app-dir /app/backend --host 0.0.0.0 --port ${PORT:-10000} --workers 1 --proxy-headers"]
