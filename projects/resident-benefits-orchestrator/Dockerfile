FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-slim
WORKDIR /app
COPY package.json ./
COPY --from=build /app/dist/src ./dist/src
COPY web ./web
COPY docs ./docs
USER node
ENV PORT=8080
EXPOSE 8080
CMD ["node", "--max-old-space-size=160", "dist/src/server.mjs"]
