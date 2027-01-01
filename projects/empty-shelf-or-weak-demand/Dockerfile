FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "duckdb==1.4.1"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1 PORT=8080
# The 60 cases and the hidden-day test are counted here, once, so that a click only reads them.
RUN python -m shelfdrop.scores
RUN useradd --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec python -m uvicorn shelfdrop.main:app --host 0.0.0.0 --port ${PORT}"]
