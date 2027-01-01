FROM golang:1.26-alpine AS build
# buf is built from its released module, so that it matches the server's processor.
RUN mkdir /buf && cd /buf && go mod init bufbin && go get github.com/bufbuild/buf/cmd/buf@v1.76.0 \
    && mkdir -p /out/clients && CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/buf github.com/bufbuild/buf/cmd/buf
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
# Every team program is built here; nothing is compiled while the app runs.
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/app .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/clients/ ./cmd/...
RUN cp -r protos /out/protos

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/ /app/
ENV PORT=8080 PROTO_DIR=/app/protos CLIENT_DIR=/app/clients PATH=/app GOMEMLIMIT=48MiB
EXPOSE 8080
CMD ["/app/app"]
