FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 HARNESS_DB=/tmp/agent-harness.db
USER app
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/health')"
CMD ["sh", "-c", "uvicorn agent_harness.api:app --host 0.0.0.0 --port ${PORT}"]
