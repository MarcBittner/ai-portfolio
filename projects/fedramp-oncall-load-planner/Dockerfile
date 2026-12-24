FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26" "scipy>=1.11" "httpx>=0.27"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1 MALLOC_ARENA_MAX=2
USER 1001
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "oncallplan.main:app", "--host", "0.0.0.0", "--port", "8080"]
