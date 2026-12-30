FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json vite.config.ts index.html ./
COPY src/ src/
RUN npm run build

FROM node:22-bookworm-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /app/dist dist
COPY server.mjs ./
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["node", "server.mjs"]
