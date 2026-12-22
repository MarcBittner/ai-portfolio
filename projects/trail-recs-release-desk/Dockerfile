FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY pyproject.toml ./
COPY src/ ./src/
RUN pip install --no-cache-dir . && rm -rf build
USER app
ENV PORT=8080 DBT_SEND_ANONYMOUS_USAGE_STATS=false OPENBLAS_NUM_THREADS=1
EXPOSE 8080
CMD ["sh", "-c", "uvicorn trailrecs.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
