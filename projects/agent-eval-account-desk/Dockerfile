FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
USER nobody
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn evaldesk.api:app --host 0.0.0.0 --port ${PORT:-8080}"]
