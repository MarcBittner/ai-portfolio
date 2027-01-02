FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "numpy>=2"
COPY src/lookfinder/ /app/src/lookfinder/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PORT=8080 OPENBLAS_NUM_THREADS=1 MALLOC_ARENA_MAX=2
USER nobody
EXPOSE 8080
CMD ["python", "-m", "lookfinder"]
