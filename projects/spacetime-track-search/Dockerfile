FROM debian:bookworm-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl g++ libboost-dev libc6-dev make
WORKDIR /app
COPY Makefile ./
RUN make third_party/httplib.h
COPY src/ src/
COPY tests/ tests/
RUN make test build/trackd

FROM debian:bookworm-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /app/build/trackd ./
COPY web/ web/
ENV PORT=8080
USER app
EXPOSE 8080
HEALTHCHECK --interval=30s --start-period=60s CMD ["./trackd", "--health"]
CMD ["./trackd"]
