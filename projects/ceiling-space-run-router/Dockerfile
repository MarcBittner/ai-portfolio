FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:8.0 AS build
ARG TARGETARCH=amd64
ENV DOTNET_CLI_TELEMETRY_OPTOUT=1
WORKDIR /src
COPY src/ ./
RUN rid=linux-x64; [ "$TARGETARCH" = arm64 ] && rid=linux-arm64; \
    dotnet restore Web/Web.csproj --locked-mode \
    && dotnet publish Web/Web.csproj -c Release -r "$rid" --self-contained --no-restore -o /out

# The drawing script writes the pictures into the repository, so the image needs no Python step.
FROM python:3.11-slim-bookworm
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /out ./
ENV PORT=8080 DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0 DOTNET_GCConserveMemory=5
USER app
EXPOSE 8080
CMD ["/app/Web"]
