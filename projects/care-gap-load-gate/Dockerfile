FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.0,<6" "psycopg[binary]>=3.2" "gunicorn>=22"
COPY src/ /app/src/
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
# The sample data is loaded at build time, so a cold start only copies the cluster.
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null \
 && /usr/lib/postgresql/15/bin/pg_ctl -D /home/app/pg -w -l /tmp/build.log -o "-k /tmp -c listen_addresses='' -c fsync=off -c max_wal_size=16MB" start \
 && DATABASE_URL="postgresql://app@/postgres?host=/tmp" python -m caregap \
 && /usr/lib/postgresql/15/bin/pg_ctl -D /home/app/pg -w stop && rm /tmp/build.log
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
