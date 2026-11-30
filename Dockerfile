FROM node:22.16.0-bookworm-slim AS frontend
WORKDIR /src/apps/web
COPY apps/web/package*.json ./
RUN npm ci
COPY apps/web/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.9.21 AS uv
FROM python:3.12.11-slim-bookworm AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /opt/ordersir
COPY apps/api/pyproject.toml apps/api/uv.lock ./
ENV UV_PYTHON_DOWNLOADS=never PATH="/opt/ordersir/.venv/bin:${PATH}"
RUN uv sync --frozen --no-dev --no-install-project
COPY apps/api/ ./
COPY --from=frontend /src/apps/web/dist ./static
RUN useradd --system --create-home ordersir && mkdir -p /data/audio && chown ordersir:ordersir /data/audio
USER ordersir
EXPOSE 3000
CMD ["sh", "-ec", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port \"${PORT:-3000}\" --workers 1"]
