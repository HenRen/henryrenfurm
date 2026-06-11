FROM python:3.11-slim AS base

WORKDIR /app

# Install system deps needed by some Python packages (e.g. cryptography)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# ── Dependency layer (cached unless requirements.txt changes) ──
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# ── Application source ─────────────────────────────────────────
COPY . .

# Non-root user for security
RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser
USER appuser

EXPOSE 8000

# Gunicorn with Uvicorn workers — production grade async server.
# WEB_CONCURRENCY can be overridden in the platform env vars.
ENV WEB_CONCURRENCY=2

CMD ["sh", "-c", \
    "gunicorn main:app \
        --worker-class uvicorn.workers.UvicornWorker \
        --workers ${WEB_CONCURRENCY} \
        --bind 0.0.0.0:8000 \
        --timeout 120 \
        --keep-alive 5 \
        --access-logfile - \
        --error-logfile -"]
