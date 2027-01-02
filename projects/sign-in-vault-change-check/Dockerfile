FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" && useradd --create-home --uid 1001 app
COPY src/ /app/src/
COPY web/ /app/web/
COPY changes/ /app/changes/
COPY cases/ /app/cases/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn vaultcheck.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
