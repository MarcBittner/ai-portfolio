FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN NG_CLI_ANALYTICS=false npm run build

FROM --platform=$BUILDPLATFORM eclipse-temurin:21-jdk AS legacy
WORKDIR /src
COPY legacy/src/ ./
RUN javac --release 21 -d /out legacy/*.java

FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:8.0 AS api
ARG TARGETARCH
WORKDIR /src
COPY src/ ./src/
RUN arch=$([ "$TARGETARCH" = amd64 ] && echo x64 || echo "$TARGETARCH"); \
    dotnet publish src/Migration.Api -c Release -r linux-$arch --self-contained false -o /out

FROM eclipse-temurin:21-jre AS jre

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=jre /opt/java/openjdk /opt/java
COPY --from=api /out ./
COPY --from=legacy /out ./legacy
COPY --from=web /web/dist/web/browser ./wwwroot
ENV PATH="/opt/java/bin:${PATH}" ASPNETCORE_URLS=http://+:8080 DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "Migration.Api.dll"]
