FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "scipy>=1.13" "numpy>=1.26"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 MALLOC_ARENA_MAX=2
RUN useradd --uid 1001 app
USER app
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "nightcover.main:app", "--host", "0.0.0.0", "--port", "8080"]
