FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim-bookworm AS python
RUN pip install --no-cache-dir "django>=5.2,<5.3" "psycopg[binary]>=3.2" "gunicorn>=23" "whitenoise>=6.7"

# Both images are Debian bookworm, so Python moves over as it is and nothing is installed with apt.
FROM postgres:17-bookworm
COPY --from=python /usr/local /usr/local
RUN ldconfig && useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1 PORT=8080 WEB_DIST=/app/web/dist DJANGO_SETTINGS_MODULE=proofdesk.settings
USER app
RUN initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null \
  && pg_ctl -D /home/app/pg -w -l /tmp/build.log -o "-k /tmp -c listen_addresses=''" start \
  && DATABASE_URL="postgresql://app@/postgres?host=/tmp" python -m django migrate --verbosity 0 \
  && pg_ctl -D /home/app/pg -w stop && rm /tmp/build.log
EXPOSE 8080
ENTRYPOINT []
CMD ["sh", "/app/start.sh"]
