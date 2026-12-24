FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build && npm prune --omit=dev

# PostgreSQL 16 with the pgvector extension; Node is copied in beside it.
FROM pgvector/pgvector:pg16
COPY --from=build /usr/local/bin/node /usr/local/bin/node
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /app/package.json ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY start.sh ./
ENV PORT=8080
USER app
RUN /usr/lib/postgresql/16/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
ENTRYPOINT []
CMD ["sh", "/app/start.sh"]
