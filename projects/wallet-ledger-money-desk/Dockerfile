FROM node:22.20-slim AS test
WORKDIR /app
COPY package.json ./
COPY . .
RUN npm test

FROM node:22.20-slim
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY package.json ./
COPY --from=test /app/src ./src
COPY --from=test /app/public ./public
USER node
EXPOSE 8080
CMD ["node", "--no-warnings", "src/server.js"]
