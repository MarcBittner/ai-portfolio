FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" && useradd --create-home --uid 1001 app
COPY src/ /app/src/
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
