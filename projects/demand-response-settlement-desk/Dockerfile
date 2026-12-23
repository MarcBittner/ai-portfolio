FROM mcr.microsoft.com/dotnet/sdk:8.0-bookworm-slim AS build
WORKDIR /src
COPY src/ ./src/
RUN dotnet publish src/SettlementDesk.Api/SettlementDesk.Api.csproj -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 desk
WORKDIR /app
COPY --from=build /out ./
COPY start.sh ./
ENV PORT=8080 DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0
USER desk
RUN /usr/lib/postgresql/15/bin/initdb -D /home/desk/pg -U desk --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
