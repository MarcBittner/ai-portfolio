FROM python:3.12-slim-bookworm AS dbt
RUN pip install --no-cache-dir "dbt-core>=1.8,<2" "dbt-duckdb>=1.8,<2"
COPY src/caredata/dbt /dbt
RUN DBT_SEND_ANONYMOUS_USAGE_STATS=false dbt compile --project-dir /dbt --profiles-dir /dbt --target-path /out

FROM python:3.12-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "duckdb>=1.1"
COPY src/ /app/src/
COPY --from=dbt /out/manifest.json /app/manifest.json
ENV PYTHONPATH=/app/src PORT=8080 DBT_MANIFEST=/app/manifest.json
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn caredata.app:app --host 0.0.0.0 --port ${PORT}"]
