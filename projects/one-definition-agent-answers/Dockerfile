FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ src/
COPY contract/ contract/
COPY prompts/ prompts/
RUN useradd --create-home --uid 1001 app
ENV PYTHONPATH=/app/src PORT=8080 POLARS_MAX_THREADS=1 TOKIO_WORKER_THREADS=1 MALLOC_ARENA_MAX=2
USER app
EXPOSE 8080
CMD ["python", "-m", "oneanswer"]
