FROM node:22-bookworm-slim AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM kong:3.9
USER root
COPY --from=build /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
COPY --from=build /src/.next/standalone /app/web
COPY --from=build /src/.next/static /app/web/.next/static
COPY gateway /app/gateway
COPY start.sh /app/start.sh
USER kong
EXPOSE 8080
ENTRYPOINT ["/bin/sh", "/app/start.sh"]
