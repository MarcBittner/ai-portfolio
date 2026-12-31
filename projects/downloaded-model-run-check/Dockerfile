FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "picklescan==1.0.5" "safetensors>=0.5" "numpy>=2.0"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER 1001
EXPOSE 8080
CMD ["sh", "-c", "uvicorn modelcheck.app:app --host 0.0.0.0 --port ${PORT}"]
