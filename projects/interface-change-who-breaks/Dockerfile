FROM bufbuild/buf:1.76.0 AS buf

FROM golang:1.26-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
ENV CGO_ENABLED=0
# Every team program is built here; nothing is compiled while the app runs.
RUN go build -trimpath -ldflags="-s -w" -o /out/app . && go build -trimpath -ldflags="-s -w" -o /out/clients/ ./cmd/...

FROM alpine:3.22
COPY --from=buf /usr/local/bin/buf /usr/local/bin/buf
COPY --from=build /out/app /app/app
COPY --from=build /out/clients /app/clients
COPY protos /app/protos
ENV PORT=8080 PROTO_DIR=/app/protos CLIENT_DIR=/app/clients GOMEMLIMIT=96MiB
USER nobody
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO /dev/null "http://127.0.0.1:${PORT}/health"
CMD ["/app/app"]
