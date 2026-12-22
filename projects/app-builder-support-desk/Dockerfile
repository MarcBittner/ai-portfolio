FROM node:22.20-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json tsconfig.web.json vite.config.ts ./
COPY src/ src/
COPY tests/ tests/
RUN npm run build

FROM node:22.20-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY --from=build /app/package.json ./
COPY --from=build /app/dist dist
USER node
EXPOSE 8080
CMD ["node", "--no-warnings", "dist/src/server/main.js"]
