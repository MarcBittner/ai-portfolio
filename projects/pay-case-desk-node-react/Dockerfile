FROM --platform=$BUILDPLATFORM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run typecheck && npm test && npm run build

# No runtime dependencies, so this stage only copies and cross-builds without emulation.
FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production PORT=8080
COPY --from=build /app/dist/src dist/src
COPY --from=build /app/dist/public dist/public
USER node
EXPOSE 8080
CMD ["node", "dist/src/main.js"]
