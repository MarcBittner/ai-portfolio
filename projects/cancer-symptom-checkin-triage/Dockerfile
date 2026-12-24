FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build && npm prune --omit=dev

FROM mysql:8.4
COPY --from=build /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
COPY --from=build /app/package.json ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY start.sh ./
# The empty data directory is prepared once here so a small host starts quickly.
RUN mkdir /opt/seed && chown mysql:mysql /opt/seed \
 && mysqld --initialize-insecure --user=mysql --datadir=/opt/seed --innodb-redo-log-capacity=8M
USER mysql
ENV PORT=8080
EXPOSE 8080
ENTRYPOINT []
CMD ["sh", "/app/start.sh"]
