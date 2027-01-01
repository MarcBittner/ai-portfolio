FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app/src PORT=8080 STATE_DIR=/tmp/editioncheck MALLOC_ARENA_MAX=2
# One layer, so what is removed does not stay in the image. The Databricks SDK is never imported.
RUN pip install --no-cache-dir "fastapi>=0.115,<1" "uvicorn>=0.30,<1" "mlflow-skinny>=3.19,<3.20" "sqlalchemy>=2,<3" \
        "alembic>=1.13,<2" "pandas>=2.2,<3" "deltalake>=1.0,<2" \
    && apt-get update && apt-get install -y --no-install-recommends binutils \
    && cd /usr/local/lib/python3.11/site-packages \
    && find . -name '*.so*' -exec strip --strip-unneeded {} + \
    && find . -type d \( -name tests -o -name test \) \( -path './pandas/*' -o -path './numpy/*' -o -path './sqlalchemy/*' \) -prune -exec rm -rf {} + \
    && pip uninstall -y databricks-sdk setuptools pip && mkdir -p databricks && touch databricks/__init__.py \
    && apt-get purge -y --auto-remove binutils && rm -rf /var/lib/apt/lists/*
COPY src ./src
# The first three versions and the held one are really built and judged here. The store keeps
# absolute paths, so it is made at the path it runs from and then set aside.
RUN python -c "from editioncheck.desk import Desk; Desk('/tmp/editioncheck')" && mv /tmp/editioncheck /app/seed \
    && python -m compileall -q src && useradd --uid 1001 app
COPY start.sh ./
USER app
EXPOSE 8080
CMD ["sh", "start.sh"]
