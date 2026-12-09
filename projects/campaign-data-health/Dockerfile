FROM node:22-slim AS ui
WORKDIR /p/frontend
COPY frontend/package.json ./
RUN npm install --no-audit --no-fund
COPY frontend/app.jsx ./
RUN mkdir -p ../src/campaign_health/static && npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.1,<6" "gunicorn>=23"
COPY src/ /app/src/
COPY --from=ui /p/src/campaign_health/static/app.js /app/src/campaign_health/static/app.js
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["sh", "-c", "gunicorn campaign_health.web:application --bind 0.0.0.0:${PORT} --workers 1 --threads 8 --worker-tmp-dir /tmp --timeout 90"]
