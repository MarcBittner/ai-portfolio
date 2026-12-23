FROM rust:1-slim-bookworm AS build
RUN apt-get update && apt-get install -y --no-install-recommends cmake g++ make && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY Cargo.toml Cargo.lock ./
COPY src src
COPY static static
RUN cargo build --release --locked

FROM debian:bookworm-slim
COPY --from=build /app/target/release/consumer-gpu-gateway /usr/local/bin/
ENV PORT=8080
EXPOSE 8080
USER nobody
CMD ["consumer-gpu-gateway"]
