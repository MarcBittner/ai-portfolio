FROM python:3.11-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "duckdb>=1.2" "pyyaml>=6"
COPY src/ /app/src/
COPY dbt/ /app/dbt/
COPY legacy/ /app/legacy/
ENV PYTHONPATH=/app/src DBT_DIR=/app/dbt LEGACY_DIR=/app/legacy PORT=8080
RUN useradd --create-home --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn onerevenue.app:app --host 0.0.0.0 --port ${PORT}"]
