FROM node:22-slim AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS api
WORKDIR /app
COPY src/ src/
COPY --from=web /app/src/Planner/wwwroot src/Planner/wwwroot
RUN dotnet publish src/Planner -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
RUN apt-get update && apt-get install -y --no-install-recommends mariadb-server && rm -rf /var/lib/apt/lists/* \
  && mkdir -p /tmp/db && chown app /tmp/db
WORKDIR /app
COPY --from=api /out ./
COPY start.sh ./
ENV PORT=8080 DOTNET_gcServer=0 DOTNET_GCConserveMemory=7
USER app
EXPOSE 8080
CMD ["sh", "start.sh"]
