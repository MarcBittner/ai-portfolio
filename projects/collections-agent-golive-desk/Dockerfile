FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY tsconfig.json ./
COPY src ./src
COPY tests ./tests
RUN npm run build && npm prune --omit=dev

FROM debian:bookworm-slim AS temporal
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
 && curl -fsSL "https://temporal.download/cli/archive/v1.1.2?platform=linux&arch=$(dpkg --print-architecture)" | tar -xz -C /usr/local/bin temporal

FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080 NODE_OPTIONS=--max-old-space-size=200
RUN useradd --create-home --uid 1001 app
COPY --from=temporal /usr/local/bin/temporal /usr/local/bin/temporal
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY public ./public
USER app
EXPOSE 8080
CMD ["node", "dist/src/main.js"]
