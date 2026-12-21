FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:8.0 AS build
ARG TARGETARCH
WORKDIR /src
COPY src/ ./src/
RUN arch=$([ "$TARGETARCH" = amd64 ] && echo x64 || echo "$TARGETARCH"); \
    dotnet publish src/ReleaseGate.Api -c Release -r linux-$arch --self-contained false -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /out ./
ENV ASPNETCORE_URLS=http://+:8080 DOTNET_EnableDiagnostics=0 REVIEWS_DB="Data Source=/tmp/reviews.db"
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "ReleaseGate.Api.dll"]
