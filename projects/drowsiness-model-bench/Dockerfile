FROM python:3.11-slim-bookworm
WORKDIR /app
COPY pyproject.toml ./
COPY src/ src/
RUN pip install --no-cache-dir . && useradd --create-home --uid 1001 app
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn drowsybench.api:app --host 0.0.0.0 --port \"${PORT}\" --workers 1"]
