FROM python:3.12-slim
WORKDIR /app
ENV DBT_SEND_ANONYMOUS_USAGE_STATS=false PYTHONUNBUFFERED=1
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir . \
    && WAREHOUSE_HOME=/app/seed python -c "from catwarehouse.app import app; app.state.warehouse.reset()" \
    && useradd --create-home app && chmod -R a+rX /app/seed
ENV WAREHOUSE_SEED=/app/seed WAREHOUSE_HOME=/tmp/catwarehouse
USER app
CMD ["sh", "-c", "exec uvicorn catwarehouse.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
