FROM python:3.11-slim
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "rank-bm25>=0.2.2" && useradd --uid 1001 app
WORKDIR /app
COPY src/ /app/src/
COPY terraform/main.tf /app/terraform/main.tf
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "companysearch"]
