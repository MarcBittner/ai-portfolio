FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "psycopg[binary]>=3.2"
COPY src/ /app/src/
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
# The two template databases are made at build time, so a cold start only copies the cluster.
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null \
 && /usr/lib/postgresql/15/bin/pg_ctl -D /home/app/pg -w -l /tmp/build.log -o "-k /tmp -c listen_addresses='' -c fsync=off -c wal_level=logical" start \
 && python -c "from rehearsal import cluster; cluster.prepare()" \
 && /usr/lib/postgresql/15/bin/pg_ctl -D /home/app/pg -w stop && rm /tmp/build.log
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
