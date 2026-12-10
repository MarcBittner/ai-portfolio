FROM python:3.11-slim
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" \
 && pip uninstall -y wheel setuptools pip && rm -rf /usr/local/lib/python3.11/ensurepip
COPY src/ /app/src/
ENV PYTHONPATH=/app/src \
    PORT=8080 \
    LLM_TIMEOUT=100
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn imgauthz.api:app --host 0.0.0.0 --port ${PORT}"]
