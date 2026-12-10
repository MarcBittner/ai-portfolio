FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONUNBUFFERED=1
USER nobody
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn processrun.api:app --host 0.0.0.0 --port ${PORT}"]
