FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src \
    PORT=8080 \
    PRACTICE_DB_PATH=/tmp/practice_api.db
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn practice_api.api:app --host 0.0.0.0 --port ${PORT}"]
