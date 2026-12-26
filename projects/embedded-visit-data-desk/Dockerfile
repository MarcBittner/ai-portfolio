FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

# The official image brings the database server, so nothing is installed here.
FROM postgres:15-bookworm
COPY --from=build /usr/local/bin/node /usr/local/bin/node
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY db ./db
COPY start.sh ./
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 NODE_OPTIONS=--max-old-space-size=112 PORT=8080 HOSTNAME=0.0.0.0
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
ENTRYPOINT []
STOPSIGNAL SIGTERM
CMD ["sh", "/app/start.sh"]
