FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json build.mjs release.json ./
COPY src ./src
COPY web ./web
RUN npm run build:web && npm prune --omit=dev

FROM mongo:7
WORKDIR /app
COPY --from=build /usr/local/bin/node /usr/local/bin/node
COPY --from=build /app/package.json /app/release.json ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/src ./src
COPY --from=build /app/dist ./dist
COPY start.sh ./
RUN mkdir -p /app/db && chown mongodb:mongodb /app/db
ENV PORT=8080 NODE_ENV=production
USER mongodb
EXPOSE 8080
ENTRYPOINT ["bash", "/app/start.sh"]
CMD []
