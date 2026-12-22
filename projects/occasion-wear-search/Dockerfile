FROM python:3.11-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "numpy>=1.26" "onnxruntime>=1.18" "tokenizers>=0.19,<1"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 MODEL_DIR=/app/model
RUN python -m outfitsearch.embed
RUN useradd --create-home --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn outfitsearch.api:app --host 0.0.0.0 --port ${PORT}"]
