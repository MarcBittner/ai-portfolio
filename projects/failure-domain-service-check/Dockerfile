FROM golang:1.24-bookworm AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /app .

FROM debian:bookworm-slim
RUN useradd --uid 1001 app
COPY --from=build /app /app
USER app
ENV PORT=8080
EXPOSE 8080
CMD ["/app"]
