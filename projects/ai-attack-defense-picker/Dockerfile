FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 MALLOC_ARENA_MAX=2 OPENBLAS_NUM_THREADS=1 PYTHONPATH=/app/src PORT=8080
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "numpy>=1.26" "pyyaml>=6"
WORKDIR /app
COPY src/ /app/src/
RUN useradd --create-home --uid 1001 app
USER app
EXPOSE 8080
CMD ["python", "-m", "defpick"]
