FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26" "model2vec>=0.3"
RUN python -c "from model2vec import StaticModel; StaticModel.from_pretrained('minishlab/potion-base-8M').save_pretrained('/app/model')" && chmod -R a+rX /app/model
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 EMBED_MODEL=/app/model HF_HUB_OFFLINE=1
RUN useradd --create-home --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn --factory launchdesk.api:create_app --host 0.0.0.0 --port ${PORT}"]
