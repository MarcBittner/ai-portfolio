FROM python:3.11-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
RUN useradd --create-home --uid 1001 app
COPY src/ /app/src/
COPY model/ /app/model/
ENV PYTHONPATH=/app/src PORT=8080 MODEL_PATH=/app/model/premium_claims.tmdl
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn claimload.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
