FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src \
    PORT=8080 \
    LLM_TIMEOUT=100
USER 1001
EXPOSE 8080
CMD ["sh", "-c", "uvicorn ragconnector.api:app --host 0.0.0.0 --port ${PORT}"]
