FROM python:3.11-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30"
COPY src/ /app/src/
RUN useradd --create-home --uid 1001 app
USER app
ENV PYTHONPATH=/app/src PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn authgate.app:app --host 0.0.0.0 --port ${PORT}"]
