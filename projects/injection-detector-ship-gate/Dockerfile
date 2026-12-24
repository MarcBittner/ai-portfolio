FROM python:3.11-slim
WORKDIR /app/src
# Two allocator arenas keep freed memory from piling up across worker threads.
ENV PYTHONUNBUFFERED=1 MALLOC_ARENA_MAX=2
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26" "scipy>=1.12" "httpx>=0.27"
COPY src/ /app/src/
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "shipgate.main:app", "--host", "0.0.0.0", "--port", "8080"]
