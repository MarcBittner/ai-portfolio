FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 postgresql-15-postgis-3 \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY pyproject.toml /app/
COPY src/ /app/src/
RUN pip install --no-cache-dir /app
COPY start.sh /app/start.sh
ENV PORT=8080
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
