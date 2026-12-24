FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY schema/ schema/
COPY server/ server/
COPY web/ web/
RUN npm run build && npm prune --omit=dev --no-audit --no-fund

FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 libstdc++6 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "PyYAML>=6"
RUN useradd --create-home --uid 1001 app
COPY --from=build /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
COPY --from=build /app/node_modules/ node_modules/
COPY --from=build /app/dist/ dist/
COPY package.json start.sh ./
COPY schema/ schema/
COPY defs/ defs/
COPY sample/ sample/
COPY server/schema.sql server/schema.sql
COPY src/ src/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PYTHON=python3 NODE_ENV=production PORT=8080
RUN python -m compileall -q src
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
