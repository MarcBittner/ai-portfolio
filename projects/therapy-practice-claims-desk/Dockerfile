FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app && mkdir /data && chown app /data
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "psycopg[binary,pool]>=3.2"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PGROOT=/data/pg
USER app
EXPOSE 8080
HEALTHCHECK --start-period=60s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/health')"
CMD ["sh", "-c", "uvicorn practice_desk.api:app --host 0.0.0.0 --port ${PORT}"]
