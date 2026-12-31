FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS api
WORKDIR /src
COPY src/ ./src/
RUN dotnet publish src/Planner.Api/Planner.Api.csproj -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=api /out ./
COPY --from=web /web/dist ./wwwroot
COPY start.sh ./
ENV DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0
EXPOSE 8080
USER postgres
CMD ["sh", "start.sh"]
