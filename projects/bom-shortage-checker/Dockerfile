FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run typecheck && npm test && npm run build && npm prune --omit=dev

FROM node:22-alpine
RUN apk add --no-cache postgresql17
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY --from=build /app/node_modules node_modules
COPY --from=build /app/dist/src dist/src
COPY --from=build /app/dist/public dist/public
COPY package.json start.sh ./
USER node
EXPOSE 8080
CMD ["sh", "start.sh"]
