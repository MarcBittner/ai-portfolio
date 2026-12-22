FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json vite.config.ts ./
COPY src src
COPY web web
RUN npm run build

FROM node:22-slim
WORKDIR /app
COPY --from=build /app/dist dist
COPY package.json ./
ENV NODE_ENV=production PORT=8080
USER node
EXPOSE 8080
CMD ["node", "dist/server.js"]
