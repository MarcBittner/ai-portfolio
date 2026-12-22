FROM python:3.11-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26" "pandas>=2.2" "statsmodels>=0.14"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
RUN useradd --create-home --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn margindesk.app:app --host 0.0.0.0 --port ${PORT}"]
