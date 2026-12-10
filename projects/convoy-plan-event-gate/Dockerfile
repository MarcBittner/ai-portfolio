FROM nats:2.10-alpine AS nats

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
COPY --from=nats /usr/local/bin/nats-server /usr/local/bin/nats-server
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "nats-py>=2.7,<3"
COPY src/ /app/src/
COPY entrypoint.sh /app/entrypoint.sh
ENV PYTHONPATH=/app/src PORT=8080 NATS_URL=nats://127.0.0.1:4222
USER app
EXPOSE 8080
CMD ["sh", "/app/entrypoint.sh"]
