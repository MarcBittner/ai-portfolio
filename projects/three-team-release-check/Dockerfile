FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "scipy>=1.11" "zstandard>=0.22"
COPY src/ /app/src/
COPY data/cases/ /app/data/cases/
COPY data/logs/ /app/data/logs/
COPY data/pairs.json data/person_marks.json /app/data/
ENV PYTHONPATH=/app/src DATA_DIR=/app/data PORT=8080 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
USER app
EXPOSE 8080
CMD ["python", "-m", "releasecheck"]
