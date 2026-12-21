FROM rust:1-slim-bookworm AS build
WORKDIR /w
COPY Cargo.toml Cargo.lock ./
COPY src ./src
COPY static ./static
COPY tests ./tests
RUN cargo test --release && cargo build --release

FROM debian:bookworm-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1001 app
COPY --from=build /w/target/release/terraform-pr-evidence-review /usr/local/bin/app
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["app"]
