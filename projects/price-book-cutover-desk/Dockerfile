FROM node:22.20-slim AS test
WORKDIR /app
COPY package*.json ./
RUN npm install --no-audit --no-fund
COPY . .
RUN npm run typecheck && npm test

FROM node:22.20-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY package*.json ./
RUN npm install --omit=dev --no-audit --no-fund && npm cache clean --force
COPY --from=test /app/src ./src
COPY --from=test /app/public ./public
USER node
EXPOSE 8080
# Baseline-only wasm compile keeps PostgreSQL inside a 256 MB container.
CMD ["node", "--liftoff-only", "--max-semi-space-size=1", "src/server.ts"]
