FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
COPY web/ /app/web/
COPY db/ /app/db/
ENV PYTHONPATH=/app/src PORT=8080 RAR_ROOT=/app
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn rar.api:app --host 0.0.0.0 --port ${PORT}"]
