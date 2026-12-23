FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM golang:1.24-bookworm AS api
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY main.go ./
COPY recon/ recon/
COPY store/ store/
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/server .

FROM alpine:3.20
RUN apk add --no-cache mariadb mariadb-client && adduser -D -u 1001 app
WORKDIR /app
COPY --from=api /out/server /app/server
COPY --from=web /web/dist /app/web/dist
COPY start.sh /app/start.sh
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
