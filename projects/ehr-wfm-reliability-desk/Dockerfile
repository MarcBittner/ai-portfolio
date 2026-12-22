FROM node:22-slim AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS api
WORKDIR /app
COPY src/ src/
COPY --from=web /app/src/Desk/wwwroot src/Desk/wwwroot
RUN dotnet publish src/Desk -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 desk
WORKDIR /app
COPY --from=api /out ./
COPY start.sh ./
ENV PORT=8080 DOTNET_gcServer=0 DOTNET_GCConserveMemory=7
USER desk
RUN /usr/lib/postgresql/15/bin/initdb -D /home/desk/pg -U desk --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "start.sh"]
