FROM mcr.microsoft.com/dotnet/sdk:8.0-noble AS build
WORKDIR /src
COPY src/ ./src/
RUN dotnet restore src/HindsightCheck/HindsightCheck.csproj --locked-mode \
    && dotnet publish src/HindsightCheck/HindsightCheck.csproj -c Release --no-restore -o /out

# The first two lines are shared with the other demos on the host. start.sh names the PostgreSQL 16 path.
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15-postgis-3 && rm -rf /var/lib/apt/lists/*
COPY --from=mcr.microsoft.com/dotnet/aspnet:8.0-bookworm-slim /usr/share/dotnet /usr/share/dotnet
RUN ln -s /usr/share/dotnet/dotnet /usr/bin/dotnet && ln -s 15 /usr/lib/postgresql/16
RUN useradd --create-home --uid 1001 desk
WORKDIR /app
COPY --from=build /out ./
COPY start.sh ./
ENV PORT=8080 DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0 DOTNET_GCConserveMemory=5
USER desk
RUN /usr/lib/postgresql/16/bin/initdb -D /home/desk/pg -U desk --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
