FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json ./
COPY server ./server
COPY web ./web
RUN npm run build && npm prune --omit=dev

# Only the server binary from the mongo image; its shell and tools are not used.
FROM mongo:7 AS mongo

FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends libcurl4 && rm -rf /var/lib/apt/lists/*
RUN groupadd --system --gid 999 mongodb && useradd --system --uid 999 --gid mongodb --home-dir /data/db --no-create-home mongodb
COPY --from=mongo /usr/bin/mongod /usr/local/bin/mongod
WORKDIR /app
COPY --from=build /app/package.json ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY start.sh ./
ENV PORT=8080 NODE_ENV=production
USER mongodb
EXPOSE 8080
ENTRYPOINT ["sh", "/app/start.sh"]
CMD []
