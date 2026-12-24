FROM mcr.microsoft.com/dotnet/sdk:8.0-noble AS build
WORKDIR /src
COPY src/ ./src/
RUN dotnet restore src/HindsightCheck/HindsightCheck.csproj --locked-mode \
    && dotnet publish src/HindsightCheck/HindsightCheck.csproj -c Release --no-restore -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0-noble
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-16 postgresql-16-postgis-3 \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 desk
WORKDIR /app
COPY --from=build /out ./
COPY start.sh ./
ENV PORT=8080 DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0 DOTNET_GCConserveMemory=5
USER desk
RUN /usr/lib/postgresql/16/bin/initdb -D /home/desk/pg -U desk --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
