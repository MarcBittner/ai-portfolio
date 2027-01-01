FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
# The lock file names only the x64 Rollup binary; add the one for this machine.
RUN npm ci --no-audit --no-fund && npm install --no-save --no-audit --no-fund "@rollup/rollup-linux-$(node -p process.arch)-musl@$(node -p 'require("rollup/package.json").version')"
COPY web ./web
RUN npm run build

FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund
COPY server ./server
COPY --from=build /app/web/dist ./web/dist
USER node
EXPOSE 8080
CMD ["node", "server/index.js"]
