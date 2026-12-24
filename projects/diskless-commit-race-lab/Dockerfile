FROM rust:1.97-slim-bookworm AS build
WORKDIR /app
COPY Cargo.toml Cargo.lock ./
COPY src src
COPY static static
RUN cargo build --release --locked

FROM debian:bookworm-slim
COPY --from=build /app/target/release/racelab /usr/local/bin/racelab
ENV PORT=8080
EXPOSE 8080
USER nobody
CMD ["racelab"]
