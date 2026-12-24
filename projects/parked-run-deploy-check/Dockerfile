FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json ./
COPY src ./src
COPY test ./test
COPY web ./web
RUN npm run typecheck && npm run build && npm prune --omit=dev

FROM postgres:17-bookworm
COPY --from=build /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
ENV NODE_ENV=production PORT=8080 NODE_OPTIONS=--max-old-space-size=96
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist/src ./dist/src
COPY --from=build /app/dist/public ./dist/public
COPY package.json start.sh ./
USER postgres
EXPOSE 8080
ENTRYPOINT []
CMD ["sh", "/app/start.sh"]
