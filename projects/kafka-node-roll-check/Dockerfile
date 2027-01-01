FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "pyyaml>=6.0" "numpy>=2.0"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
USER app
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "noderoll.main:app", "--host", "0.0.0.0", "--port", "8080"]
