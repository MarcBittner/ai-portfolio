# The rules and the page need only Go. The repair runs against two real servers, inside the image that ships.
ci_go
docker build --target check -t "vacuum-horizon-check:${GITHUB_RUN_ID:-local}" .
docker rmi "vacuum-horizon-check:${GITHUB_RUN_ID:-local}" >/dev/null
ci_image
