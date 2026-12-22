FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir "numpy>=1.26" "fastapi>=0.115" "uvicorn>=0.30"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 OMP_NUM_THREADS=1 MALLOC_ARENA_MAX=2 MALLOC_MMAP_THRESHOLD_=131072
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn patchgrader.api:app --host 0.0.0.0 --port ${PORT}"]
