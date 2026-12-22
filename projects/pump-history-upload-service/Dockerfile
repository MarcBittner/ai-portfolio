FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY src/ ./src/
RUN dotnet publish src/PumpHistory.Api/PumpHistory.Api.csproj -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
RUN apt-get update && apt-get -y --no-install-recommends upgrade && apt-get -y --no-install-recommends install postgresql-15 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=build /out ./
COPY start.sh ./
ENV PORT=8080 DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0
EXPOSE 8080
USER app
CMD ["sh", "/app/start.sh"]
