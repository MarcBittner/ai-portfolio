FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /app
COPY src/ src/
RUN dotnet publish src/Workbench -c Release -o /out

FROM mcr.microsoft.com/dotnet/aspnet:8.0
RUN useradd --create-home --uid 1001 workbench
WORKDIR /app
COPY --from=build /out ./
ENV PORT=8080 DOTNET_gcServer=0 DOTNET_GCConserveMemory=7
USER workbench
EXPOSE 8080
CMD ["dotnet", "Workbench.dll"]
