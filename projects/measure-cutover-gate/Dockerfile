FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY pyproject.toml ./
COPY src/ src/
RUN pip install --no-cache-dir .
COPY dbt/ dbt/
RUN DBT_DIR=/app/dbt python -m cutovergate.build /app/results.json
ENV RESULTS_PATH=/app/results.json PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn cutovergate.app:app --host 0.0.0.0 --port ${PORT}"]
