FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json ./
COPY src ./src
COPY test ./test
COPY web ./web
RUN npm run build && npm prune --omit=dev

FROM mongo:7
WORKDIR /app
COPY --from=build /usr/local/bin/node /usr/local/bin/node
COPY --from=build /app/package.json ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY web/index.html web/style.css ./web/
COPY start.sh ./
ENV PORT=8080 MONGO_URL=mongodb://127.0.0.1:27017 NODE_ENV=production
USER mongodb
EXPOSE 8080
ENTRYPOINT ["bash", "/app/start.sh"]
CMD []
