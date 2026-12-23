FROM python:3.12-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.110" "uvicorn>=0.29" "numpy>=1.26"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
USER 1001
EXPOSE 8080
CMD ["sh", "-c", "uvicorn exceptions_model.api:app --host 0.0.0.0 --port ${PORT}"]
