FROM node:22.20-slim AS test
WORKDIR /app
COPY package*.json ./
RUN npm install --no-audit --no-fund
COPY . .
RUN npm run typecheck && npm test && npm run build:web

FROM node:22.20-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY --from=test /app/src ./src
COPY --from=test /app/public ./public
COPY package.json ./
USER node
EXPOSE 8080
CMD ["node", "--disable-warning=ExperimentalWarning", "src/server.ts"]
