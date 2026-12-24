FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:8.0 AS build
ENV DOTNET_CLI_TELEMETRY_OPTOUT=1
WORKDIR /src
COPY src/SliceCutover.Api/ ./
RUN dotnet restore --locked-mode && dotnet publish -c Release --no-restore -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /out ./
COPY --from=web /web/dist ./wwwroot
ENV PORT=8080 DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "SliceCutover.Api.dll"]
