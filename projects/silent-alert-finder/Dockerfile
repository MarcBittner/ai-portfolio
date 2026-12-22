FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "pyyaml>=6"
COPY src/ /app/src/
COPY config/ /app/config/
ENV PYTHONPATH=/app/src CONFIG_DIR=/app/config PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn silentalerts.app:app --host 0.0.0.0 --port ${PORT}"]
