# EU chat API image (FastAPI / uvicorn). Secrets via env / compose env_file — never baked in.
# Build from repo root: docker compose build chat
FROM python:3.11-slim-bookworm

COPY --from=ghcr.io/astral-sh/uv:0.9.5 /uv /usr/local/bin/uv

WORKDIR /app

# Dependencies first (better layer cache).
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev

# Runtime trees needed by chat (KB + config). Mock script is also in the image
# so the same build can run the mock service with a different command.
COPY src/ src/
COPY config/ config/
COPY content/ content/
COPY scripts/mock_estimate/ scripts/mock_estimate/

# Traces dir for KB-miss JSONL (volume-mounted in compose).
RUN mkdir -p data/traces/kb_miss

ENV APP_ENV=prod
EXPOSE 8080

# Single worker: in-memory sessions and rate limits (D-012). No uvicorn access log (D-025).
CMD ["uv", "run", "--locked", "uvicorn", "api.main:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", "8080", "--no-access-log", "--workers", "1"]
