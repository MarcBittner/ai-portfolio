FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY src/ ./src/
RUN dotnet publish src/ReplayDesk/ReplayDesk.csproj -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /out ./
ENV PORT=8080 DOTNET_EnableDiagnostics=0 DOTNET_GCHeapHardLimit=8000000
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "ReplayDesk.dll"]
