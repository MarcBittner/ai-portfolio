FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
COPY infra/ /app/infra/
ENV PYTHONPATH=/app/src PORT=8080 INFRA_DIR=/app/infra
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn escalations.app:app --host 0.0.0.0 --port ${PORT}"]
