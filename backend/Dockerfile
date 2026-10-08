# ===========================================================================
# BusPay Backend — Dockerfile
# ===========================================================================
#
# Multi-stage build:
#   Stage 1 (builder): Install Python dependencies in an isolated layer.
#   Stage 2 (runtime): Copy only installed packages and application code.
#
# Benefits:
#   - Production image contains no build tools (pip, compilers).
#   - Smaller final image surface reduces attack surface.
#   - Layer caching: dependency layer rebuilds only when requirements.txt changes.
#
# ===========================================================================

# ---------------------------------------------------------------------------
# Stage 1 — Dependency builder
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS builder

# Prevent Python from writing .pyc files and buffering stdout/stderr.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /build

# Copy only the requirements file first to maximise Docker layer caching.
# The dependency layer is rebuilt only when requirements.txt changes.
COPY requirements.txt .

# Install dependencies into an explicit prefix so they can be copied cleanly.
RUN pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir --prefix=/install -r requirements.txt


# ---------------------------------------------------------------------------
# Stage 2 — Runtime image
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    # Add the install prefix to the Python path.
    PYTHONPATH=/app

# Create a non-root user and group for running the application.
# Never run application processes as root in production.
RUN groupadd --system buspay \
 && useradd --system --gid buspay --no-create-home buspay

WORKDIR /app

# Copy installed Python packages from builder stage.
COPY --from=builder /install /usr/local

# Copy application source.
COPY app/ ./app/
COPY migrations/ ./migrations/
COPY alembic.ini .

# Ensure the runtime user owns application files.
RUN chown -R buspay:buspay /app

USER buspay

EXPOSE 8000

# Health check so container orchestrators can detect unhealthy instances.
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health')" \
    || exit 1

# Run the application with uvicorn.
# --host 0.0.0.0: bind to all interfaces inside the container.
# --workers 1: single worker in development; override via CMD in production
#              orchestration (e.g., Gunicorn + uvicorn workers).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
