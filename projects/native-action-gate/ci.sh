# Compiles and tests inside Docker: unit and damaged-input tests under sanitizers, then the production image.
docker build --target test -t "native-action-gate-test:${GITHUB_RUN_ID:-local}" .
docker rmi "native-action-gate-test:${GITHUB_RUN_ID:-local}" >/dev/null
ci_image
