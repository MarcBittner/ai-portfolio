FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends postgresql redis-server && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "Django>=5.1,<6" "djangorestframework>=3.15" "psycopg[binary]>=3.2" "redis>=5" "rq>=2.0" "gunicorn>=23"
COPY manage.py /app/
COPY src/ /app/src/
COPY start.sh /app/
ENV PYTHONPATH=/app/src DJANGO_SETTINGS_MODULE=sot.settings PORT=8080 PGBIN=/usr/lib/postgresql/15/bin \
    PGDATA=/app/pgdata DATABASE_URL=postgres://app@127.0.0.1:5432/app
RUN mkdir -p /app/pgdata && chown app:app /app/pgdata && chmod 700 /app/pgdata
USER app
# The database is migrated and seeded at build time so a cold start only has to boot it.
RUN $PGBIN/initdb -D $PGDATA -A trust -U app >/dev/null \
    && $PGBIN/pg_ctl -D $PGDATA -o "-c listen_addresses=127.0.0.1 -k /tmp" -w start \
    && $PGBIN/createdb -h 127.0.0.1 -U app app \
    && python manage.py migrate --noinput && python manage.py seed \
    && $PGBIN/pg_ctl -D $PGDATA -w stop
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
