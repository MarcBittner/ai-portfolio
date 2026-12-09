FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npx ng build --configuration production

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS api
WORKDIR /src
COPY src/ ./src/
RUN dotnet publish src/Underwriting.Api/Underwriting.Api.csproj -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
RUN apt-get update && apt-get -y --no-install-recommends upgrade && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=api /out ./
COPY --from=web /web/dist/web/browser ./wwwroot
ENV ASPNETCORE_URLS=http://+:8080 DOTNET_EnableDiagnostics=0 Store__Kind=memory
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "Underwriting.Api.dll"]
