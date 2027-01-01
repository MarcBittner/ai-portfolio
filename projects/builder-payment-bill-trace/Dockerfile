FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
COPY docs/workflow.md docs/runbook.md /app/docs/
ENV PYTHONPATH=/app/src PORT=8080 DOCS_DIR=/app/docs
USER app
EXPOSE 8080
CMD ["python", "-m", "paytrace"]
