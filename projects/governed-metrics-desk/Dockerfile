FROM python:3.11-slim-bookworm AS compile
RUN pip install --no-cache-dir "dbt-core>=1.10" "dbt-duckdb>=1.9"
COPY dbt/ /dbt/
RUN mkdir -p /tmp/metricsdesk && dbt compile --project-dir /dbt --profiles-dir /dbt

FROM python:3.11-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "duckdb>=1.2" "pyyaml>=6"
COPY src/ /app/src/
COPY --from=compile /dbt/target/manifest.json /app/dbt/target/manifest.json
ENV PYTHONPATH=/app/src DBT_DIR=/app/dbt PORT=8080
RUN useradd --create-home --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn metricsdesk.app:app --host 0.0.0.0 --port ${PORT}"]
