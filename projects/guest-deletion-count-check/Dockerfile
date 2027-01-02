FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app && pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "duckdb>=1.1" "pyyaml>=6"
WORKDIR /app
COPY src/ /app/src/
COPY dbt/ /app/dbt/
COPY tableau/ /app/tableau/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "guestcheck"]
