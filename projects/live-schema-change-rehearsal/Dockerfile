FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN NG_CLI_ANALYTICS=false npm run build

FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:8.0 AS api
ENV DOTNET_CLI_TELEMETRY_OPTOUT=1
WORKDIR /src
COPY src/ ./src/
RUN dotnet publish src/Rehearsal.Api/Rehearsal.Api.csproj -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS runtime

FROM postgres:17-bookworm
WORKDIR /app
COPY --from=runtime /usr/share/dotnet /usr/share/dotnet
COPY --from=api /out ./
COPY --from=web /web/dist/web/browser ./wwwroot
COPY start.sh ./
ENV PATH="/usr/share/dotnet:${PATH}" DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0 DOTNET_GCHeapHardLimit=0x4000000 PORT=8080
EXPOSE 8080
USER postgres
ENTRYPOINT []
CMD ["sh", "/app/start.sh"]
