FROM python:3.11-slim
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" \
    && pip uninstall -y setuptools wheel pip
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn consent_ledger.api:app --host 0.0.0.0 --port ${PORT}"]
