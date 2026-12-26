FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "httpx>=0.27" "pyyaml>=6.0"
COPY src/ /app/src/
COPY web/ /app/web/
ENV PYTHONPATH=/app/src WEB_DIR=/app/web PYTHONDONTWRITEBYTECODE=1
USER nobody
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "recheck.main:app", "--host", "0.0.0.0", "--port", "8080"]
