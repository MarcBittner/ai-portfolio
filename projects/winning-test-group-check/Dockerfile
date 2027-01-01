# dbt, the made-up events and the count over 200 tests are needed once, at build time.
FROM python:3.11-slim AS build
WORKDIR /app
COPY pyproject.toml ./
COPY src/ src/
RUN pip install --no-cache-dir ".[build]"
RUN DATA_DIR=/out DBT_SEND_ANONYMOUS_USAGE_STATS=false python -m groupcheck.build

FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src/ src/
RUN pip install --no-cache-dir . && rm -rf src build
COPY --from=build /out /app/data
RUN useradd --uid 1001 app
ENV PORT=8080 DATA_DIR=/app/data PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "groupcheck"]
