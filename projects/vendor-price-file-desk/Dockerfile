FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.2,<6" "django-ninja>=1.4" "pydantic>=2.7" "psycopg[binary]>=3.2" "openpyxl>=3.1" "gunicorn>=25"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1 WEB_DIST=/app/web/dist
USER app
# The tables are made at build time, so a cold start only copies the cluster.
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null \
 && /usr/lib/postgresql/15/bin/pg_ctl -D /home/app/pg -w -l /tmp/build.log -o "-k /tmp -c listen_addresses='' -c fsync=off" start \
 && DATABASE_URL="postgresql://app@/postgres?host=/tmp" python -m pricefile migrate --noinput \
 && /usr/lib/postgresql/15/bin/pg_ctl -D /home/app/pg -w stop && rm /tmp/build.log
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
