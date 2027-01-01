FROM node:22-bookworm-slim AS web
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run typecheck && npm run build

# The two lines below match other demos on the host, so it stores PostgreSQL once.
FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund && npm cache clean --force
COPY src ./src
COPY --from=web /app/dist ./dist
COPY start.sh ./
USER node
RUN /usr/lib/postgresql/15/bin/initdb -D /home/node/pg -U app --auth=trust -E UTF8 --locale=C.UTF-8 --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "start.sh"]
