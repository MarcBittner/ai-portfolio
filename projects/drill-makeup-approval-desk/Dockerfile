FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:8.0 AS build
ARG TARGETARCH
WORKDIR /src
COPY src/ ./src/
RUN arch=$([ "$TARGETARCH" = arm64 ] && echo arm64 || echo x64); \
    dotnet publish src/MakeupDesk -c Release -r linux-$arch --self-contained false -o /out

# No RUN in this stage, so an arm64 image can be built on an x64 machine without emulation.
FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /out ./
ENV PORT=8080 DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "MakeupDesk.dll"]
