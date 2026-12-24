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
RUN pip install --no-cache-dir "django>=5.2,<6" "psycopg[binary]>=3.2" "gunicorn>=26" "whitenoise>=6.8"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080 WEB_DIST=/app/web/dist DJANGO_SETTINGS_MODULE=nightdesk.settings PYTHONDONTWRITEBYTECODE=1
USER app
# The tables are made here once, so a cold start only copies a ready database.
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null \
  && /usr/lib/postgresql/15/bin/pg_ctl -D /home/app/pg -w -o "-k /tmp -c listen_addresses=''" start >/dev/null \
  && DATABASE_URL=postgresql://app@/postgres PGHOST=/tmp python -m django migrate \
  && /usr/lib/postgresql/15/bin/pg_ctl -D /home/app/pg -w -m fast stop >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
