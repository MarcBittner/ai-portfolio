FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app && mkdir /data && chown app /data
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "sqlglot>=25" "duckdb>=1.1" "pyarrow>=17" "psycopg[binary]>=3.2"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PGROOT=/data/pg
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn colsync.api:app --host 0.0.0.0 --port ${PORT}"]
