#!/bin/sh
# One small supervisor starts PostgreSQL, Redis, the web, the conductor and the Celery workers.
# Each start empties its database folder first, so a restart begins clean.
set -e
exec python -m fairturn.supervisor
