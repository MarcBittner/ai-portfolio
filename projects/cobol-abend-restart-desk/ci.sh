# The tests run the compiled COBOL, so they run in the build image, next to the GnuCOBOL runtime.
tag="projects-ci-restart:${GITHUB_RUN_ID:-local}-$$"
docker build -q --target test -t "$tag" .
docker run --rm "$tag"
docker rmi "$tag" >/dev/null
ci_image
