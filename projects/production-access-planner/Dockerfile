FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json tsconfig.build.json ./
COPY src/ src/
COPY web/ web/
RUN npm run build

FROM node:22-slim
WORKDIR /app
COPY --from=build /app/dist dist
COPY package.json .
ENV PORT=8080 NODE_OPTIONS=--max-old-space-size=80
USER node
EXPOSE 8080
CMD ["node", "dist/server/server.js"]
