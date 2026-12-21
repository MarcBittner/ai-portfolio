FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
ENV NEXT_TELEMETRY_DISABLED=1
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.0" "djangorestframework>=3.15" "gunicorn>=22"
COPY src/ /app/src/
COPY --from=web /web/out /app/static_site
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1 STATIC_SITE_DIR=/app/static_site
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec gunicorn claimsdesk.wsgi:application --bind 0.0.0.0:${PORT} --workers 1 --threads 6 --timeout 120"]
