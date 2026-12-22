FROM golang:1.22-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd/ cmd/
COPY internal/ internal/
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM alpine:3.20
RUN adduser -D -u 1001 app
COPY --from=build /out/server /app/server
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["/app/server"]
