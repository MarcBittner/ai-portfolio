FROM node:22-alpine AS web
WORKDIR /web
COPY web/package.json ./
RUN npm install --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM golang:1.22-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY cmd/ cmd/
COPY internal/ internal/
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM alpine:3.20
RUN adduser -D -u 1001 app
WORKDIR /app
COPY --from=build /out/server /app/server
COPY --from=web /web/dist /app/web
ENV PORT=8080 STATIC_DIR=/app/web
USER app
EXPOSE 8080
CMD ["/app/server"]
