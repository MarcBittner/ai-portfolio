FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY index.html vite.config.ts tsconfig.json ./
COPY src/ src/
RUN npm run build

# Built files and the recorded turns only: no node_modules in the running image.
FROM node:22-slim
WORKDIR /app
COPY --from=build /app/dist/ dist/
COPY recordings/ recordings/
ENV PORT=8080 NODE_ENV=production
USER node
EXPOSE 8080
CMD ["node", "--max-old-space-size=160", "dist/server.mjs"]
