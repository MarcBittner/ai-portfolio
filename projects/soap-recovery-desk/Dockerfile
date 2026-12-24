FROM python:3.11-slim-bookworm AS base
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "psycopg[binary]>=3.2" "cryptography>=42" "lxml>=5"
COPY src/ /app/src/
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080 LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai

FROM base AS test
RUN pip install --no-cache-dir "pytest>=8" "ruff>=0.6" "httpx>=0.27"
COPY pyproject.toml /app/
COPY tests/ /app/tests/
RUN chown -R app /app
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
CMD ["sh", "-c", "ruff check --no-cache src tests && sh start.sh pytest -q -p no:cacheprovider"]

FROM base
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
