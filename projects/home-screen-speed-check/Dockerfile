FROM node:22-slim AS web
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY index.html vite.config.js ./
COPY src/ src/
RUN npm run build

FROM node:22-slim
WORKDIR /app
COPY package.json ./
COPY server/ server/
COPY --from=web /app/dist dist/
ENV PORT=8080
USER node
EXPOSE 8080
CMD ["node", "server/index.js"]
