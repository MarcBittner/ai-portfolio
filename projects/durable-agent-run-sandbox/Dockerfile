FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd -u 10001 -m app
USER 10001
ENV PORT=8080 PYTHONDONTWRITEBYTECODE=1
CMD ["sh","-c","uvicorn runplane.api:app --host 0.0.0.0 --port ${PORT}"]
