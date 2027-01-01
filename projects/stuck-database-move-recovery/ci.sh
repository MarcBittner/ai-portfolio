# ci-tools:
# The tests need PostgreSQL's server programs and a user that is not root, so they run in the image.
tag="projects-ci-build:stuckmove-${GITHUB_RUN_ID:-local}-$$"
docker build -q --target test -t "$tag-test" .
docker run --rm --init --label "$label" "$tag-test"
docker build -q -t "$tag" .
ci_container 8080 "ruby -rnet/http -e 'exit Net::HTTP.get_response(URI(%q(http://127.0.0.1:8080/health))).code == %q(200)'" \
  --memory=256m --memory-swap=256m "$tag"
docker run --rm --network host --label "$label" "$tag-test" ruby test/live_check.rb "http://127.0.0.1:$CI_PORT"
docker ps -q --filter "ancestor=$tag" | xargs -r docker rm -fv >/dev/null
docker rmi "$tag" "$tag-test" >/dev/null
