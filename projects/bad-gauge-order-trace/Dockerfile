# The Spark job runs here, once, while the image is built. Java and PySpark stay in this stage.
FROM python:3.11-slim AS tables
RUN apt-get update && apt-get install -y --no-install-recommends default-jre-headless procps && rm -rf /var/lib/apt/lists/*
WORKDIR /build
COPY requirements-build.lock ./
RUN pip install --no-cache-dir -r requirements-build.lock
COPY src/ src/
ENV PYTHONPATH=/build/src
RUN python -m gaugetrace.build /build/data

FROM python:3.11-slim
COPY requirements.lock /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements.lock
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ src/
# The app reads the Parquet exports and the practice results; the Delta tables stay with their history.
COPY --from=tables /build/data data
ENV PYTHONPATH=/app/src PORT=8080 DATA_DIR=/app/data MALLOC_ARENA_MAX=2 OPENBLAS_NUM_THREADS=1
USER app
EXPOSE 8080
CMD ["python", "-m", "gaugetrace"]
