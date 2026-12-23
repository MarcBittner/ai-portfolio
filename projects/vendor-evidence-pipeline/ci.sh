ci_python
# Again inside the image, which has the OCR engine the runner lacks.
tag="projects-ci-build:${GITHUB_RUN_ID:-local}-$$"
docker build -t "$tag" .
docker run --rm --label "$label" --user root -v "$PWD:/src:ro" "$tag" sh -c \
  'cp -r /src /tmp/p && cd /tmp/p && pip install -q pytest httpx && python -m pytest -q -rs -p no:cacheprovider'
docker rmi "$tag" >/dev/null
