FROM node:22-slim AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS api
WORKDIR /app
COPY src/SafeContact/SafeContact.csproj src/SafeContact/
RUN dotnet restore src/SafeContact
COPY src/ src/
COPY --from=web /app/src/SafeContact/wwwroot src/SafeContact/wwwroot
RUN dotnet publish src/SafeContact -c Release -o /out --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=api /out ./
ENV PORT=8080 ASPNETCORE_HTTP_PORTS= DOTNET_gcServer=0 DOTNET_GCConserveMemory=7
USER app
EXPOSE 8080
CMD ["dotnet", "SafeContact.dll"]
