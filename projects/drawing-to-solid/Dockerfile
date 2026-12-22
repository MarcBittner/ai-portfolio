FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26" "pillow>=10"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn drawing_to_solid.api:app --host 0.0.0.0 --port ${PORT}"]
