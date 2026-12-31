FROM golang:1.26-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY *.go ./
COPY static/ ./static/
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/app .

FROM alpine:3.22
RUN apk add --no-cache redis && adduser -D -u 1001 app
COPY --from=build /out/app /app/app
COPY start.sh /app/start.sh
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
