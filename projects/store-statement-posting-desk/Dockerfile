FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:8.0 AS build
ARG TARGETARCH
WORKDIR /src
COPY src/ ./src/
RUN arch=$([ "$TARGETARCH" = arm64 ] && echo arm64 || echo x64); \
    dotnet publish src/StatementDesk -c Release -r linux-$arch --self-contained false -o /out

# No RUN in this stage, so an arm64 image can be built on an x64 machine without emulation.
FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /out ./
COPY --from=web /web/dist ./wwwroot
ENV PORT=8080 DOTNET_EnableDiagnostics=0 DOTNET_gcConcurrent=0 DOTNET_GCHeapHardLimit=0x9000000
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "StatementDesk.dll"]
