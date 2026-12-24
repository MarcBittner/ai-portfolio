FROM node:22-slim AS ui
WORKDIR /ui
COPY ui/package.json ui/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY ui/ ./
RUN npm run build

FROM rust:1-slim-bookworm AS rust
WORKDIR /src
COPY Cargo.toml Cargo.lock ./
COPY crates/ crates/
COPY sample/ sample/
RUN cargo build --release --locked -p lossmap-web -p lossmap-cli

FROM debian:bookworm-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=rust /src/target/release/lossmap-web /src/target/release/lossmap /usr/local/bin/
COPY --from=ui /ui/dist /app/ui/dist
COPY sample/ /app/sample/
COPY start.sh /app/start.sh
ENV PORT=8080 WEB_DIST=/app/ui/dist
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
