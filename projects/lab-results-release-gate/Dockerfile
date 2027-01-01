FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src/ src/
# The count over past deliveries is made here, once, so the running app does not recount it.
RUN pip install --no-cache-dir . && PYTHONPATH=src python -m labgate.count \
    && pip uninstall -y lab-results-release-gate && rm -rf build src/*.egg-info
RUN useradd --create-home --uid 1001 app
ENV PYTHONPATH=/app/src PORT=8080 DAGSTER_DISABLE_TELEMETRY=1 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "labgate"]
