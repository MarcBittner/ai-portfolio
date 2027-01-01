FROM python:3.11-slim
# The database package's usual post-install start is not wanted inside an image build.
RUN apt-get update \
 && apt-get install -y --no-install-recommends mariadb-server mariadb-client nginx openssl tini \
 && rm -rf /var/lib/apt/lists/* /var/lib/mysql /usr/share/mysql/mysql-test /usr/share/doc/* /usr/share/man/*
RUN pip install --no-cache-dir "pymysql>=1.1" "ansible-core>=2.18,<2.19" && python -m compileall -q /usr/local/lib/python3.11/site-packages >/dev/null
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 DRILL_SEED=/home/app/seed USER=app MALLOC_ARENA_MAX=1 PYTHONUNBUFFERED=1
USER app
# One initialised data folder, made at build time, that every database server starts as a copy of.
RUN DRILL_SEED=/home/app/seed python -c "from breakdrill.cluster import Cluster; Cluster('/tmp/seed-state').make_seed()" \
 && rm -rf /tmp/seed-state
EXPOSE 8080
ENTRYPOINT ["tini", "--"]
CMD ["sh", "/app/src/breakdrill/start.sh"]
