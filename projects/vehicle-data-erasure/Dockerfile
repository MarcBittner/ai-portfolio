FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod *.go ./
COPY web ./web
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /app .

FROM alpine:3.20
COPY --from=build /app /app
USER nobody
ENV PORT=8080
EXPOSE 8080
CMD ["/app"]
