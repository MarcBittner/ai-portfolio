# The usual steps, then the real drills: the runner has no MariaDB or Nginx, the image does.
ci_default
tag="projects-ci-build:breakdrill-$$"
docker build -t "$tag" .
ci_container 8080 "python -c \"import json,sys,urllib.request as u; sys.exit(not json.load(u.urlopen('http://127.0.0.1:8080/health'))['service_ready'])\"" \
  --memory=256m --memory-swap=256m "$tag"
python3 tests/live_check.py "http://127.0.0.1:$CI_PORT"
docker ps -q --filter "ancestor=$tag" | xargs -r docker rm -fv >/dev/null
docker rmi "$tag" >/dev/null
