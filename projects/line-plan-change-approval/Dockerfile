FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# The server is bundled into one file, so the running image needs no packages.
FROM node:22-alpine
WORKDIR /app
COPY --from=build /app/dist/server.cjs ./
COPY --from=build /app/dist/web ./web
ENV PORT=8080 NODE_ENV=production
USER node
EXPOSE 8080
CMD ["node", "--max-old-space-size=160", "server.cjs"]
