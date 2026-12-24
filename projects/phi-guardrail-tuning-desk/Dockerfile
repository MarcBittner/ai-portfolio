FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "pyyaml>=6" "httpx>=0.27" "python-hcl2>=8.3,<9" "lark>=1.1" "duckdb>=1.1"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "guardtune.main:app", "--host", "0.0.0.0", "--port", "8080"]
