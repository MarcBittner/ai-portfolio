FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY src/CutoverDesk/ ./
RUN dotnet publish -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /out ./
ENV DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0 PORT=8080
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "CutoverDesk.dll"]
