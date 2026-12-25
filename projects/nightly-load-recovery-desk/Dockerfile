FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115,<1" "uvicorn>=0.30,<1" "pydantic>=2.7,<3" "pyyaml>=6,<7" "duckdb>=1.1,<2"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "loaddesk.main:app", "--host", "0.0.0.0", "--port", "8080"]
