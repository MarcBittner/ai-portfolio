FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-slim
WORKDIR /app
COPY --from=build /app/dist ./dist
COPY web/index.html ./web/index.html
COPY docs ./docs
USER node
ENV PORT=8080
EXPOSE 8080
CMD ["node", "--max-old-space-size=160", "dist/server.mjs"]
