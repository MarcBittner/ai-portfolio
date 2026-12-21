image="projects-ci-build:query-gate-$$"
docker build -t "$image" .
docker run --rm "$image" sh -c 'ruby test/gate_test.rb && ruby bin/gate --eval'
docker rmi "$image"
