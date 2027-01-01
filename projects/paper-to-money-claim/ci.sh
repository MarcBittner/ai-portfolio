# ci-tools: node
# A runner without Tesseract skips the OCR tests in ci_default, so they run again in the image's test stage.
ci_default
tag="projects-ci-claim:${GITHUB_RUN_ID:-local}-$$"
docker build -q --target test -t "$tag" .
docker run --rm --label "$label" "$tag"
docker rmi "$tag" >/dev/null
ci_image
