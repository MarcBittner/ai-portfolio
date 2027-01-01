# The tests need gcc, gcov and patch: run them in the image's own test stage.
image="which-tests-test:${GITHUB_RUN_ID:-local}"
docker build -q --target test -t "$image" .
docker run --rm --label "$label" "$image"
