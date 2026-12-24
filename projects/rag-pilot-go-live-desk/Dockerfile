FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26"
COPY src/ /app/src/
# One BLAS thread and one malloc arena: each extra one holds on to memory, and six large requests at once ran out.
ENV PYTHONPATH=/app/src OPENBLAS_NUM_THREADS=1 MALLOC_ARENA_MAX=1
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "golive.main:app", "--host", "0.0.0.0", "--port", "8080"]
