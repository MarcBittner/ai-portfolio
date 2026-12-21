FROM golang:1.22-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY cmd/ cmd/
COPY internal/ internal/
RUN CGO_ENABLED=0 go build -ldflags="-s -w" -o /out/server ./cmd/server

FROM alpine:3.20
RUN adduser -D -u 1001 app
COPY --from=build /out/server /app/server
ENV PORT=8080 GOMEMLIMIT=100MiB
USER app
EXPOSE 8080
CMD ["/app/server"]
