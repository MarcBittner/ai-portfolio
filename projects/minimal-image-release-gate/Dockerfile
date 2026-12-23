FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pyyaml>=6" "cryptography>=42"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn releasegate.app:app --host 0.0.0.0 --port ${PORT}"]
