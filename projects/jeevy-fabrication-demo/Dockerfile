FROM python:3.12-slim-trixie
RUN mkdir -p /etc/postgresql-common \
 && echo "create_main_cluster = false" > /etc/postgresql-common/createcluster.conf \
 && apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends postgresql-17 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1001 app \
 && mkdir -p /data && chown app /data
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "psycopg[binary,pool]>=3.2" "httpx>=0.27" "numpy>=1.26"
COPY src/ /app/src/
COPY bin/start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080 DATA_DIR=/data
USER app
EXPOSE 8080
HEALTHCHECK --start-period=60s CMD python -c "import urllib.request,os,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT','8080'), timeout=3).status == 200 else 1)"
CMD ["/app/start.sh"]
