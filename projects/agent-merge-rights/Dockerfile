FROM node:24-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM node:24-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY --from=build /app/dist ./dist
COPY sample/requirements ./sample/requirements
COPY package.json LICENSE ./
USER node
EXPOSE 8080
CMD ["node", "--max-old-space-size=96", "dist/server.mjs"]
