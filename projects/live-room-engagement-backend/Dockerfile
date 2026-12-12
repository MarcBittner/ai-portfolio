FROM python:3.11-slim
RUN apt-get update -qq && apt-get install -y --no-install-recommends postgresql \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1001 app && mkdir /data && chown app /data
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "psycopg[binary]>=3.2" "websockets>=12"
COPY src/ /app/src/
COPY entrypoint.sh /app/entrypoint.sh
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "/app/entrypoint.sh"]
HEALTHCHECK --interval=30s --timeout=3s --start-period=40s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/health'%os.environ['PORT'])"
