FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "temporalio>=1.7"
ENV TEMPORAL_DEV_DIR=/opt/temporal
RUN mkdir -p /opt/temporal && python - <<'PY'
import asyncio
from temporalio.testing import WorkflowEnvironment

async def main():
    env = await WorkflowEnvironment.start_local(download_dest_dir="/opt/temporal")
    await env.shutdown()

asyncio.run(main())
PY
RUN chown -R app /opt/temporal
COPY src/ /app/src/
COPY deploy/ /app/deploy/
ENV PYTHONPATH=/app/src PORT=8080 DEPLOY_DIR=/app/deploy
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn auction_ops.api:app --host 0.0.0.0 --port ${PORT}"]
