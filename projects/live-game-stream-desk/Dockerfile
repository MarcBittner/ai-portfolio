FROM node:22-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web ./
RUN npm run build

FROM golang:1.22-alpine AS build
WORKDIR /src
COPY go.mod main.go ./
COPY internal ./internal
RUN CGO_ENABLED=0 go build -o /app .

FROM alpine:3.20
RUN apk add --no-cache ffmpeg
WORKDIR /srv
COPY scripts/make-media.sh ./
RUN ./make-media.sh media
COPY --from=build /app ./app
COPY --from=web /web/dist ./web/dist
USER nobody
EXPOSE 8080
CMD ["./app"]
