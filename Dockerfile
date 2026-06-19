# Single-image build: FastAPI backend serves the static SPA + the JSON API.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    SENTINEL_ENVIRONMENT=production

WORKDIR /app

# Install dependencies first for better layer caching.
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# App code + static frontend.
COPY backend/ backend/
COPY frontend/ frontend/

# Persisted outputs / SQLite live here (mount a volume in production).
RUN mkdir -p backend/storage
EXPOSE 8000

# ${PORT} is provided by most PaaS platforms (Render/Railway/Fly); default 8000.
CMD ["sh", "-c", "uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8000}"]
