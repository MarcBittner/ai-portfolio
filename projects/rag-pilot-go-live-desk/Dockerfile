FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26"
COPY src/ /app/src/
# One BLAS thread: the index is small, and extra threads only cost memory.
ENV PYTHONPATH=/app/src OPENBLAS_NUM_THREADS=1
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "golive.main:app", "--host", "0.0.0.0", "--port", "8080"]
