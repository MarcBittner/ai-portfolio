FROM --platform=$BUILDPLATFORM node:20-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:8.0 AS build
ARG TARGETARCH
WORKDIR /src
COPY src/ ./src/
COPY --from=web /web/dist ./src/SquadDesk.Api/wwwroot
RUN arch=$([ "$TARGETARCH" = amd64 ] && echo x64 || echo "$TARGETARCH"); \
    dotnet publish src/SquadDesk.Api -c Release -r linux-$arch --self-contained false -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /out ./
ENV ASPNETCORE_URLS=http://+:8080 DOTNET_EnableDiagnostics=0 DOTNET_GCHeapHardLimit=0x6000000
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "SquadDesk.Api.dll"]
