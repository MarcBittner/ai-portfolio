FROM python:3.11-alpine
# The start script names PostgreSQL 15's Debian path; Alpine has 17 at another one.
RUN apk add --no-cache bash postgresql17
RUN mkdir -p /usr/lib/postgresql/15 && ln -s /usr/libexec/postgresql17 /usr/lib/postgresql/15/bin
RUN adduser -D -u 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "psycopg[binary]>=3.2"
COPY src/ /app/src/
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
