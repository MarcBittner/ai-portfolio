FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS api
WORKDIR /src
COPY src/ ./src/
RUN dotnet publish src/AccessDesk/AccessDesk.csproj -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=api /out ./
COPY --from=web /web/dist ./wwwroot
ENV PORT=8080 DOTNET_EnableDiagnostics=0 DOTNET_GCHeapHardLimit=0x9000000
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "AccessDesk.dll"]
