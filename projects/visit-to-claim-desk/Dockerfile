FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json tsconfig.json ./
RUN npm ci --no-audit --no-fund
COPY src ./src
COPY test ./test
RUN npm run build

FROM node:22-slim
WORKDIR /app
ENV PORT=8080 NODE_ENV=production
COPY package.json ./
COPY --from=build /app/dist/src ./dist/src
COPY public ./public
USER node
EXPOSE 8080
CMD ["node", "--max-old-space-size=160", "dist/src/server.js"]
