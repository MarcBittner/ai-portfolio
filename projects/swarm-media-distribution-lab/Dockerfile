FROM rust:1-slim-bookworm AS build
WORKDIR /w
COPY Cargo.toml ./
COPY src ./src
COPY static ./static
COPY tests ./tests
RUN cargo test --release && cargo build --release

FROM debian:bookworm-slim
RUN useradd --create-home --uid 1001 app
COPY --from=build /w/target/release/swarm-media-distribution-lab /usr/local/bin/lab
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["lab"]
