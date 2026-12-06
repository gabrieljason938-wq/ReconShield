# syntax=docker/dockerfile:1
# ==============================================================================
# ReconShield Assessment Engine — Backend Dockerfile
# Python 3.11+ slim base with secure non-root user execution
# ==============================================================================

FROM python:3.11-slim

# Prevent Python from writing .pyc files and enable unbuffered standard streams
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PORT=8000 \
    HOST=0.0.0.0

WORKDIR /app

# Install minimal OS dependencies required for postgres client, compilation & health checks
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /app/backend/requirements.txt

# Copy backend codebase, database migration definitions, and maintenance scripts
COPY backend /app/backend
COPY scripts /app/scripts

# Create system non-root user and assign permissions
RUN useradd -m -u 1000 reconshield && \
    mkdir -p /app/data && \
    chown -R reconshield:reconshield /app

USER reconshield

EXPOSE 8000

# Health check probing the FastAPI health endpoint
HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=5 \
    CMD curl -f http://localhost:8000/api/health || exit 1

# Default ASGI server invocation
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]

