FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM node:22-slim
WORKDIR /app
ENV PORT=8080
COPY --from=build /app/dist ./
RUN echo '{"type":"module"}' > package.json
USER node
EXPOSE 8080
CMD ["node", "server.js"]
