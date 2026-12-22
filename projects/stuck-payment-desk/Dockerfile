FROM golang:1.24-bookworm AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY *.go ./
COPY web ./web
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /app .

FROM alpine:3.21
RUN apk add --no-cache mariadb redis && adduser -D -u 10001 app
COPY --from=build /app /usr/local/bin/app
COPY start.sh /start.sh
USER app
ENV PORT=8080
EXPOSE 8080
CMD ["/bin/sh", "/start.sh"]
