FROM --platform=$BUILDPLATFORM node:20-slim AS web
WORKDIR /web
COPY web/package.json ./
RUN npm install --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.0,<6" "gunicorn>=22" "psycopg[binary]>=3.2" "dj-database-url>=2.1"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web
ENV HOME=/tmp PYTHONPATH=/app/src PORT=8080 WEB_DIST=/app/web DJANGO_SETTINGS_MODULE=vetrad.settings
USER app
EXPOSE 8080
CMD ["sh", "-c", "python -m vetrad.boot && exec gunicorn vetrad.wsgi --bind 0.0.0.0:${PORT} --workers 1 --threads 8 --timeout 120 --worker-tmp-dir /tmp"]
