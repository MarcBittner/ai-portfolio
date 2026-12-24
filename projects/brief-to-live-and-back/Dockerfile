FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM node:22-slim
WORKDIR /app
COPY --from=build /app/dist ./dist
ENV PORT=8080 NODE_ENV=production
USER node
EXPOSE 8080
CMD ["node", "--disable-warning=ExperimentalWarning", "--max-old-space-size=120", "dist/server/main.js"]
