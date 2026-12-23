FROM python:3.11-slim-bookworm
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY web ./web
RUN pip install --no-cache-dir .
ENV WEB_DIR=/app/web PORT=8080
USER 65534
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn adpipe.api:app --host 0.0.0.0 --port ${PORT}"]
