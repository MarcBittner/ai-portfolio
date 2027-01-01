FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
# nats-server-bin is the queue's server itself, built for x86-64 and ARM.
RUN pip install --no-cache-dir fastapi==0.115.14 uvicorn==0.35.0 pydantic==2.11.7 nats-py==2.11.0 nats-server-bin==2.15.4
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["python", "-m", "nodeorder"]
