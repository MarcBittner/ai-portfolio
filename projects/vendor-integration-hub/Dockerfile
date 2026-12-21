FROM node:22.20-slim AS test
WORKDIR /app
COPY package*.json ./
RUN npm install --no-audit --no-fund
COPY . .
RUN npm run typecheck && npm test

FROM node:22.20-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY package.json ./
COPY --from=test /app/src ./src
COPY --from=test /app/sdk ./sdk
USER node
EXPOSE 8080
CMD ["node", "--max-old-space-size=96", "src/server.ts"]
