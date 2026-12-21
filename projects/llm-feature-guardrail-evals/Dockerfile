FROM node:22.20-slim AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/package*.json web/
RUN npm --prefix web ci --no-audit --no-fund
COPY . .
RUN npm test && npm run build

FROM node:22.20-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY package*.json ./
RUN npm ci --omit=dev --no-audit --no-fund && npm cache clean --force
COPY --from=build /app/dist/src ./dist/src
COPY --from=build /app/web/dist/browser ./web/dist/browser
USER node
EXPOSE 8080
CMD ["node", "--max-old-space-size=120", "dist/src/main.js"]
