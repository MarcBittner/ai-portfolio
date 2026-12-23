FROM rust:1-slim-bookworm AS build
WORKDIR /w
COPY Cargo.toml Cargo.lock build.rs ./
COPY proto ./proto
COPY src ./src
COPY static ./static
RUN cargo build --release --locked

FROM debian:bookworm-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends curl && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1001 app
COPY --from=build /w/target/release/goal-reward-delivery-lab /usr/local/bin/app
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["app"]
