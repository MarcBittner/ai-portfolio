FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir . \
 && python -c "from model2vec import StaticModel; StaticModel.from_pretrained('minishlab/potion-base-8M').save_pretrained('/app/model')"
ENV EMBEDDING_MODEL_DIR=/app/model HF_HUB_OFFLINE=1
EXPOSE 8000
CMD ["sh", "-c", "uvicorn matter_retrieval.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
