FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
USER nobody
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "uvicorn release_evidence.app:app --host 0.0.0.0 --port ${PORT}"]
