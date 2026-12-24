FROM python:3.12-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
RUN useradd --create-home --uid 1001 app
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn instantpay.api:app --host 0.0.0.0 --port ${PORT}"]
