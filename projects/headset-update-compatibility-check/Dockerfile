# Every build step runs on the builder's own processor and cross-builds for the target, and the
# last stage runs nothing, so an arm64 image can be built on an x64 machine without emulation.
FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM --platform=$BUILDPLATFORM golang:1.26 AS oasdiff
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=linux GOARCH=$TARGETARCH go install -trimpath -ldflags="-s -w" github.com/oasdiff/oasdiff@v1.47.0 \
    && cp "$(find /go/bin -type f -name oasdiff)" /oasdiff

FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:10.0 AS api
ARG TARGETARCH
WORKDIR /src
COPY contracts/ ./contracts/
COPY src/ ./src/
RUN arch=$([ "$TARGETARCH" = amd64 ] && echo x64 || echo "$TARGETARCH"); \
    dotnet publish src/Platform.Api -c Release -r linux-$arch --self-contained true \
      -p:InvariantGlobalization=true -p:PublishReadyToRun=true -p:DebugType=none -o /out

FROM python:3.11-slim
WORKDIR /app
COPY --from=api /out ./
COPY --from=oasdiff /oasdiff /usr/local/bin/oasdiff
COPY --from=web /web/dist ./web
ENV PORT=8080 WEB_DIST=/app/web HOME=/tmp DOTNET_EnableDiagnostics=0 DOTNET_gcServer=0 DOTNET_GCConserveMemory=5
USER 1001
EXPOSE 8080
CMD ["/app/Platform.Api"]
