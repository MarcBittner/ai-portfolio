FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM mcr.microsoft.com/dotnet/sdk:8.0-bookworm-slim AS build
WORKDIR /src
COPY src/ ./src/
RUN dotnet publish src/OfferDesk.Api/OfferDesk.Api.csproj -c Release -o /out -p:UseAppHost=false

FROM postgres:15-bookworm
COPY --from=mcr.microsoft.com/dotnet/aspnet:8.0-bookworm-slim /usr/share/dotnet /usr/share/dotnet
RUN ln -s /usr/share/dotnet/dotnet /usr/bin/dotnet && useradd --create-home --uid 1001 desk
WORKDIR /app
COPY --from=build /out ./
COPY --from=web /web/dist ./wwwroot
COPY start.sh ./
ENV PORT=8080 DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0 DOTNET_GCConserveMemory=5 DOTNET_GCHeapHardLimit=0x6400000
USER desk
RUN /usr/lib/postgresql/15/bin/initdb -D /home/desk/pg -U desk --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
ENTRYPOINT []
CMD ["sh", "/app/start.sh"]
