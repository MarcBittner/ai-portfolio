# The rehearsal tests need real postgres and pgbouncer programs, which the image carries.
ci_default
docker build -q --target test -t "surge-check-test:$$" .
docker run --rm --memory 256m "surge-check-test:$$"
docker rmi "surge-check-test:$$" >/dev/null
ci_image
