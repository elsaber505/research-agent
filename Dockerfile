# --- Build the React frontend ---
FROM node:22-slim AS web
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# vite.config.js writes the build to ../web/dist
RUN npm run build

# --- Python app ---
FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

# No Ollama in the container, so use Gemini for the fast model too.
# "none" is required: unset, config.py falls back to localhost:11434.
ENV STRONG_MODEL=gemini/gemini-3.5-flash-lite \
    STRONG_API_BASE=none \
    FAST_MODEL=gemini/gemini-3.1-flash-lite \
    FAST_API_BASE=none

# Install dependencies first so this layer is cached across code changes
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .
COPY --from=web /app/web/dist ./web/dist

RUN useradd --create-home app && chown -R app /app
USER app

EXPOSE 8000
# Without a shutdown timeout, an open progress stream blocks stopping until the run ends
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "5"]
