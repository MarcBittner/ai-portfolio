FROM node:22.20-slim AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run typecheck && npm test && npm run build

FROM node:22.20-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY --from=build /app/dist ./dist
COPY --from=build /app/public ./public
RUN echo '{"type":"module"}' > package.json
USER node
EXPOSE 8080
CMD ["node", "dist/server.js"]
