FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
RUN pip install --no-cache-dir --no-compile --root-user-action=ignore "fastapi>=0.115" "uvicorn>=0.30"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080
RUN useradd --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn silentsensor.app:app --host 0.0.0.0 --port ${PORT}"]
