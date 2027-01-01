FROM --platform=$BUILDPLATFORM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json ./
COPY src/ src/
COPY data/ data/
RUN npm run build && npm run data && npm prune --omit=dev

FROM python:3.11-slim
WORKDIR /app
COPY --from=node:22-slim /usr/local/bin/node /usr/local/bin/node
COPY --from=build /app/node_modules node_modules
COPY --from=build /app/dist dist
COPY --from=build /app/firms firms
COPY package.json ./
COPY data/ data/
COPY web/ web/
COPY force-app/ force-app/
ENV PORT=8080 NODE_NO_WARNINGS=1
USER 1001
EXPOSE 8080
CMD ["node", "--max-old-space-size=160", "dist/server.js"]
