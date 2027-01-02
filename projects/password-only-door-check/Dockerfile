FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PORT=8080
USER nobody
EXPOSE 8080
CMD ["sh", "-c", "exec python -m uvicorn doorcheck.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
