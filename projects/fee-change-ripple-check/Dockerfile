FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:10.0 AS build
ARG TARGETARCH
WORKDIR /src
COPY Directory.Build.props ./
COPY src/ ./src/
RUN arch=x64; [ "$TARGETARCH" = arm64 ] && arch=arm64; \
    dotnet publish src/Desk/Desk.csproj -c Release -r linux-$arch --self-contained -o /out

# The two lines below match other demos on the host, so it stores PostgreSQL once.
FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /out/ /app/
COPY start.sh /app/start.sh
ENV PORT=8080 DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0 DOTNET_gcConcurrent=0 DOTNET_GCConserveMemory=9
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
