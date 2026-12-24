FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "duckdb>=1.1" "jinja2>=3.1" "pyyaml>=6"
COPY src/ /app/src/
COPY dbt/ /app/dbt/
ENV PYTHONPATH=/app/src PROJECT_ROOT=/app PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn launchdesk.api:app --host 0.0.0.0 --port ${PORT}"]
