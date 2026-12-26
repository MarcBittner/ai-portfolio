FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
ENV DOTNET_CLI_TELEMETRY_OPTOUT=1
WORKDIR /src
COPY src/SafeRepro/ ./
RUN dotnet publish -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /out ./
ENV PORT=8080 DOTNET_gcServer=0 DOTNET_GCHeapHardLimitPercent=50
EXPOSE 8080
USER app
CMD ["sh", "-c", "ASPNETCORE_HTTP_PORTS=$PORT exec dotnet SafeRepro.dll"]
