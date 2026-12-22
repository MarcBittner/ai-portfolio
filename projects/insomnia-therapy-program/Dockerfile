FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.1,<6" "strawberry-graphql>=0.260" "psycopg[binary]>=3.2" "gunicorn>=23" "whitenoise>=6.7"
COPY src/ /app/src/
COPY --from=web /web/out /app/web/out
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080 WEB_DIST=/app/web/out
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
