FROM node:22-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json ./
COPY src/ src/
COPY web/ web/
RUN npm run build && npm prune --omit=dev --no-audit --no-fund

FROM postgres:17-bookworm
COPY --from=build /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
COPY --from=build /app/node_modules/ node_modules/
COPY --from=build /app/dist/ dist/
COPY package.json start.sh ./
ENV PORT=8080
USER postgres
EXPOSE 8080
ENTRYPOINT []
CMD ["sh", "/app/start.sh"]
