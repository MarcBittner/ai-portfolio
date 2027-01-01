# The tests need Podman's generator. Without one on the machine, take it from the image's first stage.
if [ ! -x "${QUADLET_BIN:-/usr/libexec/podman/quadlet}" ]; then
  tag="projects-ci-quadlet:${GITHUB_RUN_ID:-local}-$$"
  docker build -q --target quadlet -t "$tag" . >/dev/null
  id=$(docker create --label "$label" "$tag")
  docker cp "$id:/quadlet" "$scratch/quadlet"
  docker rm "$id" >/dev/null
  docker rmi "$tag" >/dev/null
  export QUADLET_BIN="$scratch/quadlet"
fi
ci_default
