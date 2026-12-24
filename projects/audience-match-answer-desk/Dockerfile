FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.12-slim-bookworm AS warehouse
RUN pip install --no-cache-dir "duckdb>=1.1" "dbt-core>=1.8,<2" "dbt-duckdb>=1.8,<2"
COPY src/ /app/src/
RUN PYTHONPATH=/app/src python -m audiencedesk.build /app/build

FROM python:3.12-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "duckdb>=1.1" "numpy>=1.26"
COPY src/ /app/src/
COPY --from=warehouse /app/build /app/build
COPY --from=web /web/dist /app/web/dist
ENV PYTHONPATH=/app/src PORT=8080 BUILD_DIR=/app/build WEB_DIST=/app/web/dist OPENBLAS_NUM_THREADS=1
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn audiencedesk.app:app --host 0.0.0.0 --port ${PORT}"]
