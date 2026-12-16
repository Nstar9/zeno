# Zeno API
#
# Two things here are deliberate and easy to get wrong:
#
# 1. We bind to $PORT. Cloud Run and most container hosts assign it (8080 by
#    default), and a container that hardcodes a port never passes its health
#    check.
# 2. We do NOT run migrations at container start. Autoscaled instances booting
#    together would race the same migration. Run `flask db upgrade` once per
#    release, before the new version takes traffic. (docker-compose.yml does it
#    in a one-off service for local use.)

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dependencies first, so an application change does not reinstall the world.
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .

# Run unprivileged. Nothing in the app needs root, and a compromised
# extraction path should not own the container.
RUN useradd --create-home --uid 10001 zeno && chown -R zeno:zeno /app
USER zeno

EXPOSE 8080

# Worker sizing for Cloud Run, not for a long-lived VM. Cloud Run adds
# instances under load, so the job here is to use one instance's CPU well:
# a couple of processes, threads for the IO-bound work, and no gunicorn
# timeout because Cloud Run enforces the request deadline itself.
#
# --preload shares import memory across workers. Safe here because nothing
# opens a database connection at import time.
CMD exec gunicorn app:app \
    --bind "0.0.0.0:${PORT:-8080}" \
    --workers 2 \
    --threads 8 \
    --worker-tmp-dir /dev/shm \
    --timeout 0 \
    --graceful-timeout 30 \
    --max-requests 1000 \
    --max-requests-jitter 100 \
    --preload \
    --access-logfile - \
    --error-logfile -
