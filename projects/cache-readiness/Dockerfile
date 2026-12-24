FROM redis:7.4.6-bookworm AS redis
FROM prom/prometheus:v3.5.0 AS prometheus
FROM oliver006/redis_exporter:v1.74.0 AS exporter

FROM golang:1.24-bookworm AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags=-s -o /out/cachecheck ./cmd/cachecheck

# ci.sh runs the tests here, against the same redis-server and promtool the image ships.
FROM build AS test
COPY --from=redis /usr/local/bin/redis-server /usr/local/bin/
COPY --from=prometheus /bin/promtool /usr/local/bin/

FROM grafana/grafana:11.6.5 AS grafana

FROM debian:bookworm-slim AS grafana-trim
COPY --from=grafana /usr/share/grafana /grafana
RUN find /grafana -name '*.map' -delete

FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y -qq --no-install-recommends libssl3 >/dev/null && rm -rf /var/lib/apt/lists/*
COPY --from=redis /usr/local/bin/redis-server /usr/local/bin/
COPY --from=prometheus /bin/prometheus /usr/local/bin/
COPY --from=exporter /redis_exporter /usr/local/bin/
COPY --from=grafana-trim /grafana /opt/grafana
RUN ln -s /opt/grafana/bin/grafana /usr/local/bin/grafana
COPY --from=build /out/cachecheck /usr/local/bin/
COPY deploy /app/deploy
# Collect garbage early in all four Go programs: the whole container has to fit in 256 MB.
ENV GRAFANA_HOME=/opt/grafana GOGC=30
RUN useradd --uid 10001 --no-create-home --home-dir /tmp --shell /usr/sbin/nologin lab
USER 10001:10001
EXPOSE 8080
CMD ["cachecheck", "serve-lab", "--deploy", "/app/deploy"]
