FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "duckdb==2.0.1" "numpy>=1.26" "scikit-learn>=1.5"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
USER nobody
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "replaygate.main:app", "--host", "0.0.0.0", "--port", "8080"]
