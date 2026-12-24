FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build && npm prune --omit=dev

FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY package.json ./
COPY src/engine ./src/engine
COPY src/server ./src/server
COPY public ./public
COPY org ./org
USER node
EXPOSE 8080
CMD ["node", "src/server/server.js"]
