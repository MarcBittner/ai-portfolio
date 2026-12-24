FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM golang:1.26-bookworm AS api
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY *.go ./
COPY plan/ plan/
COPY store/ store/
COPY graph/ graph/
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/desk .

FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=api /out/desk /app/desk
COPY --from=web /web/dist /app/web/dist
COPY start.sh /app/start.sh
ENV PORT=8080 WEB_DIST=/app/web/dist
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
