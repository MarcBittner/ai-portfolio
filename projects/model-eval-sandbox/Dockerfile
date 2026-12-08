FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends util-linux && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 DATA_DIR=/tmp/mes-data
USER app
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8080')+'/health')"
CMD ["sh", "-c", "uvicorn model_eval_sandbox.api:app --host 0.0.0.0 --port ${PORT}"]
