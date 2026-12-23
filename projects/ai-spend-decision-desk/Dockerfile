FROM python:3.11-slim-bookworm AS warehouse
RUN pip install --no-cache-dir "dbt-core>=1.9,<1.11" "dbt-duckdb>=1.9,<1.11" "duckdb==1.4.4"
COPY dbt/ /dbt/
WORKDIR /dbt
RUN DESK_DB=/dbt/warehouse.duckdb dbt build --profiles-dir .

FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "duckdb==1.4.4"
COPY src/ /app/src/
COPY --from=warehouse --chown=app /dbt/warehouse.duckdb /app/data/warehouse.duckdb
ENV PYTHONPATH=/app/src PORT=8080 DESK_DB=/app/data/warehouse.duckdb
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn desk.main:app --host 0.0.0.0 --port ${PORT}"]
