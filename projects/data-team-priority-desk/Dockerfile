FROM python:3.11-slim-bookworm AS warehouse
RUN pip install --no-cache-dir "dbt-duckdb>=1.9,<2"
WORKDIR /build/dbt
COPY dbt/ ./
RUN WAREHOUSE_PATH=/build/dbt/warehouse.duckdb dbt build --project-dir . --profiles-dir .

FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "duckdb>=1.1"
COPY src/ /app/src/
COPY dbt/models/ /app/dbt/models/
COPY --from=warehouse /build/dbt/warehouse.duckdb /app/dbt/warehouse.duckdb
COPY --from=warehouse /build/dbt/target/run_results.json /app/dbt/target/run_results.json
ENV PYTHONPATH=/app/src DBT_DIR=/app/dbt PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn priodesk.api:app --host 0.0.0.0 --port ${PORT}"]
