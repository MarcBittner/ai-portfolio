FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM golang:1.22-bookworm AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY *.go ./
RUN CGO_ENABLED=0 go build -o /out/server .

FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 ca-certificates && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /out/server /app/server
COPY --from=web /web/dist /app/web
COPY start.sh /app/start.sh
ENV PORT=8080 STATIC_DIR=/app/web
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
