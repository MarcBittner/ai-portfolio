FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY src/ShareGate/ShareGate.csproj src/ShareGate/packages.lock.json ./
RUN dotnet restore --locked-mode
COPY src/ShareGate/ ./
RUN dotnet publish -c Release -o /out --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /out ./
COPY --from=web /web/dist ./wwwroot
ENV PORT=8080 DOTNET_gcServer=0 DOTNET_GCHeapHardLimit=0x6000000 DOTNET_EnableDiagnostics=0
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec dotnet ShareGate.dll --urls http://0.0.0.0:$PORT"]
