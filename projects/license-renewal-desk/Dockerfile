FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build && npm prune --omit=dev

FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN ln -s /usr/lib/postgresql/*/bin /opt/pgbin && install -d -o node -g node /opt/pg
USER node
RUN /opt/pgbin/initdb -D /opt/pg -U node --auth=trust --no-sync --wal-segsize=1 >/dev/null
USER root
WORKDIR /app
COPY --from=build /app/package.json ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY start.sh ./
ENV PORT=8080 NODE_ENV=production
USER node
EXPOSE 8080
CMD ["sh", "start.sh"]
