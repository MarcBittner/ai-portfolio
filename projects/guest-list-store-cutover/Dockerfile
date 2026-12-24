FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json vite.config.ts ./
COPY src ./src
RUN npm run build

FROM postgres:17-bookworm
COPY --from=build /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
COPY sql ./sql
COPY start.sh ./
COPY --from=build /app/dist ./dist
ENV PORT=8080 WEB_DIST=/app/dist/web SQL_DIR=/app/sql NODE_ENV=production
RUN install -d -o postgres /opt/pg
USER postgres
RUN initdb -D /opt/pg/data -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
ENTRYPOINT []
CMD ["sh", "/app/start.sh"]
