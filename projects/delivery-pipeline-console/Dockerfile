FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM golang:1.24-bookworm AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd ./cmd
COPY internal ./internal
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server
ARG TEMPORAL_CLI_VERSION=1.5.1
RUN curl -fsSL "https://github.com/temporalio/cli/releases/download/v${TEMPORAL_CLI_VERSION}/temporal_cli_${TEMPORAL_CLI_VERSION}_linux_$(dpkg --print-architecture).tar.gz" | tar -xz -C /out temporal

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/server /server
COPY --from=build /out/temporal /temporal
COPY --from=web /web/dist /dist
ENV PORT=8080 STATIC_DIR=/dist TEMPORAL_CLI=/temporal GOMEMLIMIT=96MiB
EXPOSE 8080
USER nonroot:nonroot
ENTRYPOINT ["/server"]
