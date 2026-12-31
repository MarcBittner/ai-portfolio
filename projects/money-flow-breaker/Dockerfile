FROM node:22-alpine AS manifests
WORKDIR /app
COPY package.json package-lock.json ./
COPY packages/breaker/package.json packages/breaker/
COPY packages/breaker/bin packages/breaker/bin
COPY packages/flows/package.json packages/flows/
COPY apps/api/package.json apps/api/
COPY apps/web/package.json apps/web/

FROM manifests AS build
RUN npm ci --no-audit --no-fund
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM manifests AS modules
# Prisma's command-line tool and what only it loads are used at build time, not by the running API.
RUN npm ci --no-audit --no-fund --omit=dev -w money-flow-breaker -w gift-flow -w api \
 && cd node_modules && rm -rf prisma typescript effect @electric-sql @types @prisma/studio-core @prisma/engines @prisma/dev

# Alpine's PostgreSQL package with Node: a fraction of the size of the Debian images.
FROM node:22-alpine AS base
RUN apk add --no-cache bash postgresql17
WORKDIR /app

# The database of the demo, with the migrations applied once here instead of at every start.
FROM base AS data
COPY --from=build --chown=postgres /app /app
RUN install -d -o postgres /srv/pg
USER postgres
RUN initdb -D /srv/pg -A trust --no-sync --wal-segsize=1 >/dev/null \
  && pg_ctl -D /srv/pg -w -o "-k /tmp -c listen_addresses=''" start \
  && createdb -h /tmp app \
  && cd packages/flows \
  && DATABASE_URL="postgresql://postgres@localhost/app?host=/tmp" node ../../node_modules/prisma/build/index.js migrate deploy \
  && pg_ctl -D /srv/pg -w stop

FROM base
COPY --from=modules /app /app
COPY --from=build /app/packages/breaker/dist packages/breaker/dist
COPY --from=build /app/packages/flows/dist packages/flows/dist
COPY --from=build /app/apps/api/dist apps/api/dist
COPY --from=build --chown=postgres /app/apps/web/.next/standalone apps/web/.next/standalone
COPY --from=data --chown=postgres /srv/pg /srv/pg
COPY start.sh ./
USER postgres
ENV PORT=8080
EXPOSE 8080
ENTRYPOINT []
CMD ["bash", "/app/start.sh"]
