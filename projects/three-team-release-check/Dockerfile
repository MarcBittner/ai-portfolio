FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "scipy>=1.11"
COPY src/ /app/src/
COPY data/ /app/data/
COPY logs/ /app/logs/
ENV PYTHONPATH=/app/src RELEASECHECK_ROOT=/app PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "releasecheck"]
