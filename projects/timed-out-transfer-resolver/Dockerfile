FROM python:3.11-alpine
RUN apk add --no-cache postgresql15 libstdc++ \
 && mkdir -p /usr/lib/postgresql/15 && ln -s /usr/libexec/postgresql15 /usr/lib/postgresql/15/bin
RUN adduser -D -u 1001 app
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY src/ /app/src/
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
