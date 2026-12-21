FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
USER app
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8080')+'/health')"
CMD ["sh", "-c", "uvicorn doc_model_lab.api:app --host 0.0.0.0 --port ${PORT}"]
