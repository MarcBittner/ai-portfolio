FROM node:20-alpine AS web
WORKDIR /w
COPY web/package.json ./web/
RUN cd web && npm install --no-audit --no-fund --no-package-lock
COPY web/ ./web/
COPY src/GaDesk.Api/wwwroot/ ./src/GaDesk.Api/wwwroot/
RUN cd web && npx tsc

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY src/ ./src/
COPY --from=web /w/src/GaDesk.Api/wwwroot/app.js ./src/GaDesk.Api/wwwroot/app.js
RUN dotnet publish src/GaDesk.Api/GaDesk.Api.csproj -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
RUN apt-get update && apt-get -y --no-install-recommends upgrade && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=build /out ./
ENV PORT=8080 DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0
EXPOSE 8080
USER app
CMD ["sh", "-c", "ASPNETCORE_URLS=http://+:${PORT} exec dotnet GaDesk.Api.dll"]
