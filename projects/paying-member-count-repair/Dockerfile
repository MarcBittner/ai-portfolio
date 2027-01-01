FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "duckdb==2.0.1" "numpy>=2" "scipy>=1.14" \
    && find /usr/local/lib/python3.11/site-packages -type d \( -name tests -o -name __pycache__ \) -prune -exec rm -rf {} +
COPY src/ /app/src/
COPY dbt/compiled/ /app/dbt/compiled/
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1 PORT=8080 OPENBLAS_NUM_THREADS=1 MALLOC_ARENA_MAX=2
RUN useradd --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec python -m uvicorn memberdesk.api:app --host 0.0.0.0 --port ${PORT:-8080}"]
