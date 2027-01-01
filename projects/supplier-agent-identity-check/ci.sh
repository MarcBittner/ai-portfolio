# The tests drive a real Unbound. A runner without one runs them in the demo's own image.
if command -v unbound >/dev/null || [ -x /usr/sbin/unbound ]; then
  ci_default
else
  tag="projects-ci-build:${GITHUB_RUN_ID:-local}-$$"
  docker build -t "$tag" .
  docker run --rm --label "$label" -v "$PWD:/project:ro" "$tag" sh -ec '
    cp -r /project /tmp/p && cd /tmp/p
    python -m venv --system-site-packages /tmp/v && . /tmp/v/bin/activate
    pip install -q --disable-pip-version-check "pytest>=8" "ruff>=0.6" "httpx>=0.27"
    ruff check src tests && pytest -q -p no:cacheprovider'
  docker rmi "$tag" >/dev/null
fi
