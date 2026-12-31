FROM debian:bookworm-slim AS tools
RUN apt-get update && apt-get install -y --no-install-recommends cmake g++ make nlohmann-json3-dev && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY CMakeLists.txt ./
COPY include include
COPY src src
COPY tests tests

FROM tools AS test
RUN cmake -B build -DSANITIZE=ON && cmake --build build -j2 && ctest --test-dir build --output-on-failure

FROM tools AS build
RUN cmake -B build -DCMAKE_EXE_LINKER_FLAGS=-static && cmake --build build -j2 --target bringup-bench && mkdir /out && cp build/bringup-bench /out/ && strip /out/bringup-bench

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/bringup-bench /bringup-bench
COPY static /static
ENV PORT=8080 PAGE=/static/index.html
EXPOSE 8080
CMD ["/bringup-bench"]
