FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "numpy>=1.26" "pyyaml>=6"
COPY src/ /app/src/
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080 OPENBLAS_NUM_THREADS=1 MALLOC_ARENA_MAX=2
USER nobody
EXPOSE 8080
CMD ["sh", "-c", "exec python -m uvicorn paidoff.api:app --host 0.0.0.0 --port $PORT"]
