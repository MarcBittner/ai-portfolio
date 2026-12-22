FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "duckdb>=1.1"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn prodmaster.api:app --host 0.0.0.0 --port ${PORT:-8080}"]
