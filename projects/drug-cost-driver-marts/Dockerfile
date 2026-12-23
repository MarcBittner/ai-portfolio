FROM python:3.12-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "duckdb>=1.1"
COPY src/ /app/src/
COPY dbt/ /app/dbt/
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn drugcost.app:app --host 0.0.0.0 --port ${PORT}"]
