FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.0,<5.3" "gunicorn>=22"
COPY src/ /app/src/
COPY infra/ /app/infra/
ENV PYTHONPATH=/app/src PORT=8080 DJANGO_SETTINGS_MODULE=policyflow.settings DB_PATH=/tmp/policyflow.sqlite3 INFRA_DIR=/app/infra
USER app
EXPOSE 8080
CMD ["sh", "-c", "gunicorn policyflow.wsgi:application --bind 0.0.0.0:${PORT} --workers 1 --threads 4 --timeout 120"]
