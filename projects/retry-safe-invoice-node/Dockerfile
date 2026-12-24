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
COPY --from=build /app/package.json ./
COPY --from=build /app/dist dist/
COPY --from=build /app/web/dist web/dist/
ENV PORT=8080 NODE_ENV=production
USER node
EXPOSE 8080
CMD ["node", "--max-old-space-size=192", "dist/server/main.js"]
