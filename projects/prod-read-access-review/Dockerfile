FROM python:3.11-alpine
RUN apk add --no-cache postgresql17 && adduser -D -u 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115,<1" "uvicorn>=0.30" "psycopg[binary]>=3.2"
COPY src/ src/
COPY web/ web/
COPY start.sh .
ENV PORT=8080 PYTHONPATH=/app/src PYTHONUNBUFFERED=1
USER app
RUN /usr/libexec/postgresql17/initdb -D /home/app/pg -U postgres --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
