FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM postgres:17-bookworm
COPY --from=node:22-bookworm-slim /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
COPY --from=build /app/dist ./dist
COPY start.sh package.json ./
ENV PATH=/usr/lib/postgresql/17/bin:$PATH PORT=8080 NODE_ENV=production
RUN mkdir -p /var/lib/narrow && chown postgres /var/lib/narrow
USER postgres
# The 90 days are made here, by running the callers with a fast clock, so that the container starts quickly.
RUN initdb -D /var/lib/narrow/pg -U postgres --auth=trust --no-sync --wal-segsize=1 >/dev/null \
  && pg_ctl -D /var/lib/narrow/pg -w -o "-k /tmp -c listen_addresses=127.0.0.1 -c fsync=off -c max_wal_size=32MB" start >/dev/null \
  && DATABASE_URL=postgres://postgres@127.0.0.1:5432/postgres node dist/control.js --seed \
  && pg_ctl -D /var/lib/narrow/pg -w -m fast stop >/dev/null
EXPOSE 8080
ENTRYPOINT []
CMD ["sh", "/app/start.sh"]
