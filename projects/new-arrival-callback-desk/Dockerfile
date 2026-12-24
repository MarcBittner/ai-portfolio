FROM --platform=$BUILDPLATFORM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json vite.config.ts ./
COPY src/ ./src/
RUN npm run build

FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=build /app/dist ./dist
COPY src/server/schema.sql src/server/sample.sql ./sql/
COPY start.sh ./
ENV PORT=8080 SQL_DIR=/app/sql WEB_DIR=/app/dist/web NODE_ENV=production NODE_OPTIONS=--max-old-space-size=96
USER node
RUN /usr/lib/postgresql/15/bin/initdb -D /home/node/pg -U node --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
