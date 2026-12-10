FROM postgrest/postgrest:v13.0.4 AS postgrest

FROM python:3.11-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-17 libpq5 libgmp10 zlib1g \
    && rm -rf /var/lib/apt/lists/*
COPY --from=postgrest /bin/postgrest /usr/local/bin/postgrest
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PG_BIN=/usr/lib/postgresql/17/bin
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn quotegate.api:app --host 0.0.0.0 --port ${PORT}"]
