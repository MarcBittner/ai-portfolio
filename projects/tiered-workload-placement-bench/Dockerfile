FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app && mkdir /data && chown app /data
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "duckdb>=1.1"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 TIERBENCH_DIR=/data
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn tierbench.api:app --host 0.0.0.0 --port ${PORT}"]
