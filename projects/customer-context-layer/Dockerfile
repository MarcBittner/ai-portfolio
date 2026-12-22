FROM python:3.11-slim-bookworm AS warehouse
WORKDIR /build
RUN pip install --no-cache-dir "dbt-core==1.12.8" "dbt-duckdb==1.12.0" "duckdb==1.5.6"
COPY dbt/ dbt/
RUN WAREHOUSE=/build/warehouse.duckdb dbt build --project-dir dbt --profiles-dir dbt

FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "duckdb==1.5.6" "pyyaml>=6"
COPY src/ /app/src/
COPY --from=warehouse /build/warehouse.duckdb /app/warehouse.duckdb
ENV PYTHONPATH=/app/src PORT=8080 WAREHOUSE=/app/warehouse.duckdb
USER app
EXPOSE 8080
CMD ["python", "-m", "ctxlayer"]
