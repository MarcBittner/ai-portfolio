FROM golang:1.22-alpine AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /gate .

FROM alpine:3.20
COPY --from=build /gate /app/gate
USER 65534
ENV PORT=8080
EXPOSE 8080
CMD ["/app/gate"]
