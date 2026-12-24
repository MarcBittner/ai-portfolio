FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM rust:1-slim-bookworm AS build
WORKDIR /w
COPY Cargo.toml Cargo.lock ./
COPY src ./src
COPY samples ./samples
RUN cargo build --release --locked

FROM clickhouse/clickhouse-server:24.8.14.39 AS clickhouse

FROM debian:bookworm-slim
RUN useradd --create-home --uid 1001 app
COPY --from=clickhouse /usr/bin/clickhouse /usr/local/bin/clickhouse
COPY --from=build /w/target/release/live-model-change-rollout /usr/local/bin/
COPY --from=web /web/dist /app/web/dist
ENV PORT=8080 WEB_DIST=/app/web/dist CLICKHOUSE_BIN=/usr/local/bin/clickhouse
USER app
EXPOSE 8080
CMD ["live-model-change-rollout"]
