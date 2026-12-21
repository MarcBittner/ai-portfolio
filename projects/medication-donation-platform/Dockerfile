FROM --platform=$BUILDPLATFORM node:20-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run typecheck && npm run test && npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.1,<5.3" "gunicorn>=22" "psycopg[binary]>=3.2"
COPY src/ /app/src/
COPY --from=web /src/medication_donation/static/app.js /app/src/medication_donation/static/app.js
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec gunicorn medication_donation.wsgi:application --bind 0.0.0.0:${PORT} --workers 1 --threads 4 --worker-tmp-dir /tmp --timeout 60"]
