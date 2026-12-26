FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG TARGETARCH
WORKDIR /src
COPY src/ ./src/
# Compiled ahead of time, because the compiler inside the app would otherwise load slowly on a small machine.
RUN arch=$([ "${TARGETARCH:-amd64}" = amd64 ] && echo x64 || echo "$TARGETARCH"); \
    dotnet publish src/EditReview -c Release -r linux-$arch --self-contained false -p:PublishReadyToRun=true -o /out

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
COPY --from=build /out ./
ENV PORT=8080 ASPNETCORE_HTTP_PORTS= DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0 DOTNET_gcConcurrent=0 DOTNET_GCConserveMemory=7 DOTNET_GCHeapHardLimit=0x6000000
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "EditReview.dll"]
