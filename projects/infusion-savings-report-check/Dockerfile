# The dbt models, delay curves, ranges and the count over the invented employers run here, once.
FROM python:3.11-slim AS build
WORKDIR /app
RUN pip install --no-cache-dir "numpy>=1.26" "duckdb>=1.1" "dbt-core>=1.9" "dbt-duckdb>=1.9"
COPY src/ /app/src/
COPY dbt/ /app/dbt/
RUN PYTHONPATH=/app/src python -m infusionsave.build

# Serving needs only the standard library and the stored result.
FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /app/src/infusionsave /app/infusionsave
ENV PYTHONPATH=/app PORT=8080
USER app
EXPOSE 8080
CMD ["python", "-m", "infusionsave.server"]
