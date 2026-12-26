FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG TARGETARCH
ENV DOTNET_CLI_TELEMETRY_OPTOUT=1
WORKDIR /src
COPY src/ ./src/
# Compiled ahead of time, so that the first visitor after a pause waits less.
RUN arch=$([ "${TARGETARCH:-amd64}" = amd64 ] && echo x64 || echo "$TARGETARCH"); \
    dotnet publish src/HandoffCall -c Release -r linux-$arch --self-contained false -p:PublishReadyToRun=true -o /out

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
COPY --from=build /out ./
COPY --from=web /web/dist ./web
ENV PORT=8080 ASPNETCORE_HTTP_PORTS= DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0 DOTNET_gcConcurrent=0 DOTNET_GCHeapHardLimit=0x6000000
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "HandoffCall.dll"]
