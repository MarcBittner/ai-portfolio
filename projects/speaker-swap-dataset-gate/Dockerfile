FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26" "httpx>=0.27" "python-multipart>=0.0.9"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MALLOC_ARENA_MAX=2 MALLOC_MMAP_THRESHOLD_=131072
USER app
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "swapgate.main:app", "--host", "0.0.0.0", "--port", "8080"]
