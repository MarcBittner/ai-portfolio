FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY src/SafeHandoff/ ./
# No runtime identifier: the output runs on x64 and on ARM.
RUN dotnet publish -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
COPY --from=build /out ./
COPY --from=web /web/dist ./wwwroot
ENV DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0 PORT=8080
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "SafeHandoff.dll"]
