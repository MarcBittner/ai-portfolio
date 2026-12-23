FROM golang:1.22-alpine AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/desk .

FROM alpine:3.20
RUN adduser -D -u 1001 app
USER app
COPY --from=build /out/desk /usr/local/bin/desk
ENV PORT=8080
EXPOSE 8080
CMD ["desk"]
