FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY src/MovePlanner/ ./
RUN dotnet publish -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:10.0-alpine
WORKDIR /app
COPY --from=build /out ./
ENV DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0 PORT=8080
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "MovePlanner.dll"]
