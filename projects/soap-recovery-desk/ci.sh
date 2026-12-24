# The restore test needs pg_dump and pg_restore beside the server, so tests run inside the image.
docker build -q --target test -t soap-recovery-desk-test . >/dev/null
docker run --rm --label "$label" -e LLM_GATEWAY_URL= soap-recovery-desk-test
