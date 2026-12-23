FROM python:3.11-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
RUN useradd --uid 1001 app
USER app
ENV PYTHONPATH=/app/src PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn oversharing.app:app --host 0.0.0.0 --port ${PORT}"]
