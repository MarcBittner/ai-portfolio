FROM python:3.11-alpine3.25 AS packages
WORKDIR /build
COPY pyproject.toml ./
RUN python -c "import tomllib; print('\n'.join(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies']))" > requirements.txt \
 && pip install --no-cache-dir --no-compile -r requirements.txt

FROM edoburu/pgbouncer:v1.26.2-p0 AS pooler

# All three images are Alpine with the same libc and OpenSSL, so Python and PgBouncer can be copied in.
FROM postgres:16-alpine3.25 AS app
COPY --from=packages /usr/local/ /usr/local/
COPY --from=packages /usr/lib/libbz2.so.1 /usr/lib/libintl.so.8 /usr/lib/
COPY --from=pooler /usr/bin/pgbouncer /usr/local/bin/pgbouncer
COPY --from=pooler /usr/lib/libevent-2.1.so.7 /usr/lib/
WORKDIR /app
COPY src/ /app/src/
RUN python -m compileall -q /app/src
ENV PYTHONPATH=/app/src PORT=8080 PYTHONUNBUFFERED=1 PG_TEMPLATE=/var/lib/lab-template
RUN install -d -o postgres /var/lib/lab-template
USER postgres
RUN initdb -D /var/lib/lab-template -U platform --auth=trust --no-sync --wal-segsize=1 >/dev/null

FROM app AS test
USER root
RUN pip install --no-cache-dir "pytest>=8" "httpx>=0.27"
COPY pyproject.toml ./
COPY tests/ /app/tests/
USER postgres
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

FROM app
EXPOSE 8080
ENTRYPOINT []
CMD ["python", "-m", "surgecheck"]
