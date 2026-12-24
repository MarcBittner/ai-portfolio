FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi==0.115.6" "uvicorn==0.34.0" "pydantic==2.10.4" "httpx==0.28.1"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
USER 1001
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "harvestdesk.main:app", "--host", "0.0.0.0", "--port", "8080"]
