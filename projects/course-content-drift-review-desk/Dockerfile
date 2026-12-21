FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY pyproject.toml README.md ./
RUN pip install --no-cache-dir "django>=5.0,<5.3" "graphene-django>=3.2" "gunicorn>=22" "whitenoise>=6.6" \
    && pip install --no-cache-dir "pytest>=8" "pytest-django>=4.8" 
COPY src/ /app/src/
COPY tests/ /app/tests/
RUN PYTHONPATH=/app/src python -m pytest -q -p no:cacheprovider tests && pip uninstall -y pytest pytest-django
COPY --from=web /web/dist /app/static
ENV PYTHONPATH=/app/src PORT=8080 STATIC_DIR=/app/static DB_PATH=/tmp/drift-desk.sqlite3
USER app
EXPOSE 8080
CMD ["sh", "-c", "python -m desk.boot && exec gunicorn drift_desk.wsgi:application --bind 0.0.0.0:${PORT} --workers 1 --threads 4"]
