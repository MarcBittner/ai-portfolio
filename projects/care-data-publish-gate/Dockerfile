FROM python:3.12-slim AS compile
WORKDIR /app
RUN pip install --no-cache-dir "dbt-core>=1.9,<2" "dbt-duckdb>=1.9,<2"
COPY src/ src/
COPY dbt/ dbt/
RUN PYTHONPATH=src python -m caregate.compile

FROM python:3.12-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "duckdb>=1.1,<2"
COPY src/ src/
COPY --from=compile /app/src/caregate/plan.json src/caregate/plan.json
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn caregate.api:app --host 0.0.0.0 --port ${PORT}"]
