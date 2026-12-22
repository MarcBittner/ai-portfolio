FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:8.0 AS build
ARG TARGETARCH
WORKDIR /src
COPY src/ ./src/
RUN dotnet publish src/Packager.Api/Packager.Api.csproj -c Release -a $TARGETARCH --self-contained false -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /out ./
ENV ASPNETCORE_URLS=http://+:8080 DOTNET_EnableDiagnostics=0 LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai
EXPOSE 8080
USER app
ENTRYPOINT ["dotnet", "Packager.Api.dll"]
