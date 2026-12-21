FROM node:22.20-slim AS test
WORKDIR /app
COPY . .
RUN npm test

FROM node:22.20-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY --from=test /app/package.json ./
COPY --from=test /app/src ./src
USER node
EXPOSE 8080
CMD ["node", "src/server.js"]
