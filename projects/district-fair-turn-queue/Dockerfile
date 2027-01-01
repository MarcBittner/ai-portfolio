# The two lines below match other demos on the host, so it stores PostgreSQL once.
FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN apt-get update && apt-get install -y --no-install-recommends redis-server && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
# "aws" adds the CloudWatch publisher used by infra/; the demo is built without it.
ARG EXTRAS=""
COPY pyproject.toml /app/
COPY src/ /app/src/
RUN pip install --no-cache-dir ".${EXTRAS:+[$EXTRAS]}" && rm -rf /app/build /app/src /app/pyproject.toml
COPY start.sh /app/start.sh
# One memory pool per thread is not worth it in processes this small.
ENV PORT=8080 PYTHONDONTWRITEBYTECODE=1 MALLOC_ARENA_MAX=2
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
