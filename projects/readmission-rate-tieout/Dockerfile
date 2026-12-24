FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "duckdb>=2.0"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1
USER app
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "readmit_tieout.main:app", "--host", "0.0.0.0", "--port", "8080"]
