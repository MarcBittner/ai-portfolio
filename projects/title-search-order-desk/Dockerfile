FROM node:26-trixie-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund && npm cache clean --force
COPY src ./src
RUN node src/bundle.ts
# The Temporal SDK ships its native bridge for every platform; keep this one.
RUN cd node_modules/@temporalio/core-bridge/releases && find . -mindepth 1 -maxdepth 1 ! -name "$(uname -m)-unknown-linux-gnu" -exec rm -rf {} +

FROM node:26-trixie-slim AS temporal
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
 && curl -fsSL "https://temporal.download/cli/archive/latest?platform=linux&arch=$(dpkg --print-architecture)" \
  | tar -xz -C /usr/local/bin temporal

# This base and PostgreSQL line are shared with the other demos on the host; Node 26 is copied over it.
FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && rm -rf /var/lib/apt/lists/*
COPY --from=temporal /usr/local/bin/node /usr/local/bin/temporal /usr/local/bin/
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY --from=deps /app ./
COPY public ./public
COPY start.sh ./
USER node
EXPOSE 8080
CMD ["sh", "start.sh"]
