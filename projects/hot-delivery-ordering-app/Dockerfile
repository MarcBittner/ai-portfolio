FROM node:22-slim AS web
WORKDIR /app
ENV CI=1
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production
COPY package.json ./
COPY server server
COPY src/domain src/domain
COPY --from=web /app/dist dist
USER node
EXPOSE 8080
CMD ["node", "server/index.ts"]
