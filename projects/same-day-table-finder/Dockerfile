FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json tsconfig.web.json ./
COPY src/ src/
COPY test/ test/
COPY web/ web/
RUN npm run build && npm prune --omit=dev

FROM node:22-slim
WORKDIR /app
COPY --from=build /app/package.json ./
COPY --from=build /app/node_modules node_modules
COPY --from=build /app/dist dist
COPY web/index.html web/style.css web/
ENV PORT=8080
USER node
EXPOSE 8080
CMD ["node", "dist/src/server.js"]
