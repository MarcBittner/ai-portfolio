FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npx ng build --configuration production

FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund
COPY src ./src
COPY start.sh ./
COPY --from=web /web/dist/web/browser ./web/dist/web/browser
ENV NODE_ENV=production PORT=8080
EXPOSE 8080
USER node
RUN /usr/lib/postgresql/15/bin/initdb -D /home/node/pg -U node --auth=trust --no-sync --wal-segsize=1 >/dev/null
CMD ["sh", "/app/start.sh"]
