FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PORT=8080
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/themed_requests ./themed_requests
USER 65534
EXPOSE 8080
CMD ["sh", "-c", "exec python -m uvicorn themed_requests.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
