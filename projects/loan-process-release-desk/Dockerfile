FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run typecheck && npm test && npm run build

FROM node:22-alpine
WORKDIR /app
COPY --from=build /app/dist/server.mjs dist/server.mjs
COPY --from=build /app/public public
COPY --from=build /app/process process
USER node
ENV PORT=8080
EXPOSE 8080
CMD ["node", "--max-old-space-size=64", "dist/server.mjs"]
