FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# The server only hands out files, so the running image has no packages and no Postgres.
FROM node:22-slim
WORKDIR /app
COPY --from=build /app/dist ./dist
COPY server.ts package.json ./
ENV PORT=8080 NODE_ENV=production
USER node
EXPOSE 8080
CMD ["node", "server.ts"]
