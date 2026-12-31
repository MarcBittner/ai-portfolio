FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# The build cache, the compiler (unused by `next start`) and the musl binaries are dead weight here.
RUN npm run build && npm prune --omit=dev \
 && rm -rf .next/cache node_modules/@next/swc-* node_modules/@duckdb/*-musl node_modules/@img/*musl* node_modules/@img/sharp-wasm32

FROM node:22-bookworm-slim
# The Snowflake driver needs the system CA store.
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=build --chown=node:node /app/package.json /app/next.config.mjs ./
COPY --from=build --chown=node:node /app/node_modules ./node_modules
COPY --from=build --chown=node:node /app/.next ./.next
COPY --from=build --chown=node:node /app/sql ./sql
COPY --from=build --chown=node:node /app/spcs ./spcs
USER node
ENV NODE_ENV=production PORT=8080 NEXT_TELEMETRY_DISABLED=1
EXPOSE 8080
CMD ["node_modules/.bin/next", "start"]
