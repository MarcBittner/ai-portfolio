FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "pypdf>=5" "pillow>=10" "scikit-learn>=1.5"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src \
    LLM_TIMEOUT=100 \
    PORT=8080 \
    OMP_NUM_THREADS=1 \
    OMP_THREAD_LIMIT=1 \
    LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn ictrag.api:app --host 0.0.0.0 --port \"${PORT}\""]
