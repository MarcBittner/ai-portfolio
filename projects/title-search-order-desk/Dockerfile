FROM node:26-trixie-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund && npm cache clean --force
COPY src ./src
RUN node src/bundle.ts

FROM node:26-trixie-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql ca-certificates curl \
 && curl -fsSL "https://temporal.download/cli/archive/latest?platform=linux&arch=$(dpkg --print-architecture)" \
  | tar -xz -C /usr/local/bin temporal \
 && apt-get purge -y curl && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY --from=deps /app ./
COPY public ./public
COPY start.sh ./
USER node
EXPOSE 8080
CMD ["sh", "start.sh"]
