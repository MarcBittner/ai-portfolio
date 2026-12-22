# Swift runs in its own image; the build directory stays inside the throwaway container.
docker run --rm --label "$label" -v "$PWD:/src:ro" -w /src swift:6.0-noble swift test --scratch-path /tmp/build
