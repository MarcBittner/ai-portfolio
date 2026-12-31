FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npx ng build --configuration production

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY src/ ./src/
RUN dotnet publish src/Licence.Api/Licence.Api.csproj -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
RUN apt-get update && apt-get -y --no-install-recommends upgrade && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=build /out ./
COPY --from=web /web/out ./wwwroot/
ENV PORT=8080 DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0
EXPOSE 8080
USER app
CMD ["sh", "-c", "ASPNETCORE_URLS=http://+:${PORT} exec dotnet Licence.Api.dll"]
