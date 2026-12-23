FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY pyproject.toml ./
COPY src/ ./src/
RUN pip install --no-cache-dir .
ENV LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai PORT=8080 LITELLM_LOCAL_MODEL_COST_MAP=True OMP_THREAD_LIMIT=1
USER app
EXPOSE 8080
CMD ["python", "-m", "vendorpipe"]
