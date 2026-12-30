FROM python:3.12-slim AS train
WORKDIR /ml
COPY ml/ ./
RUN pip install --no-cache-dir -r requirements.txt && python -W ignore train.py --out /artifacts

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS api
WORKDIR /src
COPY src/ ./src/
RUN dotnet publish src/Gate.Api/Gate.Api.csproj -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=api /out ./
COPY --from=train /artifacts ./artifacts
ENV ASPNETCORE_URLS=http://+:8080 DOTNET_EnableDiagnostics=0
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "Gate.Api.dll"]
