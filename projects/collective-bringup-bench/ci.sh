# Compiles and tests inside Docker: unit and damaged-input tests under sanitizers, then the production image.
docker build --target test -t "collective-bringup-bench-test:${GITHUB_RUN_ID:-local}" .
docker rmi "collective-bringup-bench-test:${GITHUB_RUN_ID:-local}" >/dev/null
ci_image
