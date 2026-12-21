FROM node:20-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY tsconfig.json tsconfig.build.json ./
COPY src src
RUN npm run build && npm prune --omit=dev

FROM node:20-bookworm-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY --from=build --chown=app /app/node_modules node_modules
COPY --from=build --chown=app /app/dist dist
COPY --chown=app public public
USER app
EXPOSE 8080
CMD ["node", "--max-old-space-size=160", "dist/main.js"]
