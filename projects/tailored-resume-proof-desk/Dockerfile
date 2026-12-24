FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run typecheck && npm run build && npm prune --omit=dev --no-audit --no-fund

FROM postgres:17-bookworm
COPY --from=build /usr/local/bin/node /usr/local/bin/node
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /app/package.json /app/start.sh ./
COPY --from=build /app/node_modules node_modules
COPY --from=build /app/src src
COPY --from=build /app/migrations migrations
COPY --from=build /app/dist dist
ENV NODE_ENV=production PORT=8080
USER app
RUN initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
ENTRYPOINT []
CMD ["sh", "/app/start.sh"]
