FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "duckdb>=1.0" "fastembed>=0.4"
# the root filesystem is read-only at run time, so the embedding model is baked in here
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5', cache_dir='/app/models')" && chmod -R a+rX /app/models
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 MODEL_DIR=/app/models HF_HUB_OFFLINE=1
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn itadvisor.api:app --host 0.0.0.0 --port ${PORT}"]
