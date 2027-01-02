# The build runs on the builder's own processor and cross-builds for the target, and the last
# stage runs nothing, so an arm64 image can be built on an x64 machine without emulation.
FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG TARGETARCH
ENV DOTNET_CLI_TELEMETRY_OPTOUT=1
WORKDIR /src
COPY src/ ./src/
RUN arch=$([ "$TARGETARCH" = arm64 ] && echo arm64 || echo x64); \
    dotnet publish src/LineStop -c Release -r linux-$arch --self-contained true \
      -p:InvariantGlobalization=true -p:PublishReadyToRun=true -p:DebugType=none -o /out

FROM python:3.11-slim
WORKDIR /app
COPY --from=build /out ./
ENV PORT=8080 HOME=/tmp DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0 DOTNET_GCConserveMemory=5
USER 1001
EXPOSE 8080
CMD ["/app/LineStop"]
