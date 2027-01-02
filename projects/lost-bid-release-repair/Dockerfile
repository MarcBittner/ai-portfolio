FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json tsconfig.build.json vite.config.ts ./
COPY src/ src/
COPY scripts/ scripts/
COPY data/ data/
COPY web/ web/
RUN npm run build && rm -rf node_modules && npm ci --omit=dev --no-audit --no-fund

FROM node:22-alpine
WORKDIR /app
COPY --from=build /app/package.json ./
COPY --from=build /app/node_modules node_modules/
COPY --from=build /app/dist/src dist/src/
COPY --from=build /app/dist/web dist/web/
ENV PORT=8080 NODE_ENV=production
USER 1001
EXPOSE 8080
CMD ["node", "--max-old-space-size=160", "dist/src/server/main.js"]
