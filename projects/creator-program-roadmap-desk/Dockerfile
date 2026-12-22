FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY tsconfig.json tsconfig.web.json ./
COPY src ./src
COPY tests ./tests
COPY web ./web
COPY scripts ./scripts
RUN npm run build

FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
RUN useradd --create-home --uid 1001 app
COPY --from=build /app/dist ./dist
COPY --from=build /app/public ./public
USER app
EXPOSE 8080
CMD ["node", "--disable-warning=ExperimentalWarning", "dist/src/server.js"]
