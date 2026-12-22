FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json ./
COPY src ./src
COPY web ./web
COPY tests ./tests
RUN npm run build && npm prune --omit=dev

FROM node:22-slim
WORKDIR /app
COPY package.json ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
ENV PORT=8080 NODE_ENV=production
USER node
EXPOSE 8080
CMD ["node", "--max-old-space-size=128", "dist/src/server.js"]
