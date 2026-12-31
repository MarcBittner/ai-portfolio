FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "httpx>=0.27" "opentelemetry-api>=1.28"
# The agent library goes under /app, beside the code: the shared demo host runs /app with its own base packages.
RUN pip install --no-cache-dir --no-deps --target /app/vendor pydantic-ai-slim==2.85.0 pydantic-graph==2.85.0 genai-prices==0.4.2 griffelib==2.5.0 httpx2==2.18.4 httpcore2==2.18.4 truststore==0.10.5 logfire-api==6.3.0
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn arharness.api:app --host 0.0.0.0 --port ${PORT}"]
