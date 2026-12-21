FROM node:20-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY tsconfig.json ./
COPY src ./src
COPY web ./web
COPY tests ./tests
COPY public ./public
RUN npm run build && npm prune --omit=dev

FROM node:20-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
RUN useradd --create-home --uid 1001 app
COPY --from=build /app/dist ./dist
COPY --from=build /app/public ./public
USER app
EXPOSE 8080
CMD ["node", "dist/src/server.js"]
