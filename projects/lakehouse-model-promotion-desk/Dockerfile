FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 MLFLOW_DISABLE_TELEMETRY=true GIT_PYTHON_REFRESH=quiet STATE_DIR=/app/state
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir . && \
    python -c "from pathlib import Path; from promodesk.desk import Desk; Desk(Path('/app/state'))" && \
    cp -r /app/state /app/seed && useradd -r app && chown -R app /app
COPY start.sh ./
USER app
EXPOSE 8080
CMD ["sh", "start.sh"]
