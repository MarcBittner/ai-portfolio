FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:8.0 AS build
ARG TARGETARCH
ENV DOTNET_CLI_TELEMETRY_OPTOUT=1
WORKDIR /src
COPY src/ ./src/
# Compiled ahead of time for the target processor: the first review would otherwise wait for the C# compiler itself.
RUN case "${TARGETARCH:-$(uname -m)}" in arm64|aarch64) rid=linux-musl-arm64 ;; *) rid=linux-musl-x64 ;; esac \
 && dotnet publish src/QueryReview/QueryReview.csproj -c Release -r $rid --self-contained false -p:PublishReadyToRun=true -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0-alpine
WORKDIR /app
COPY --from=build /out ./
ENV PORT=8080 DOTNET_gcServer=0 DOTNET_GCHeapHardLimit=0x5800000 DOTNET_TieredPGO=0 DOTNET_GCConserveMemory=5 DOTNET_EnableDiagnostics=0
USER app
EXPOSE 8080
CMD ["dotnet", "QueryReview.dll"]
