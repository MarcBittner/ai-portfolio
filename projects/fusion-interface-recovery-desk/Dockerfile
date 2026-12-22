FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build && npm prune --omit=dev

FROM node:22-slim
WORKDIR /app
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY --from=build /app/sample ./sample
COPY --from=build /app/xslt ./xslt
COPY package.json ./
ENV PORT=8080
USER node
EXPOSE 8080
CMD ["node", "--max-old-space-size=128", "dist/src/server.js"]
