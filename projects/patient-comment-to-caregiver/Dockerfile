FROM node:22-bookworm-slim AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build && npm prune --omit=dev

FROM mariadb:11.4
COPY --from=build /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
COPY --from=build /src/package.json ./
COPY --from=build /src/node_modules ./node_modules
COPY --from=build /src/dist ./dist
COPY start.sh ./
# An empty data folder is made here, so that a cold start only copies it.
RUN mkdir /db-template && chown mysql /db-template && mariadb-install-db --no-defaults --user=mysql --datadir=/db-template \
  --innodb-log-file-size=16M --auth-root-authentication-method=normal --skip-test-db >/dev/null
USER mysql
ENV PORT=8080 NODE_ENV=production
EXPOSE 8080
ENTRYPOINT []
CMD ["/bin/sh", "/app/start.sh"]
