# The page is built ahead of time and committed under src/callprep/static, so no Node is needed here.
FROM python:3.11-alpine3.20
RUN apk add --no-cache postgresql15
RUN adduser -D -u 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "psycopg[binary,pool]>=3.2"
COPY src/ /app/src/
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080
USER app
RUN /usr/libexec/postgresql15/initdb -D /home/app/pg -U app --auth=trust -E UTF8 --locale=C.UTF-8 --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
