FROM node:22.20-slim AS test
WORKDIR /app
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run typecheck && npm run build:web && npm test

FROM node:22.20-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY package*.json ./
RUN npm ci --omit=dev --no-audit --no-fund && npm cache clean --force
COPY --from=test /app/src ./src
COPY --from=test /app/public ./public
USER node
EXPOSE 8080
CMD ["node", "src/server.ts"]
