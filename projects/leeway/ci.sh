# ci-tools: node
# Unit and API tests, the same against the real public file, the page, then the tour in a real browser.
export LEEWAY_PAIR_CAP=200
ci_python dev
cd web; ci_node; cd ..

. "$scratch/v/bin/activate"
export LEEWAY_ROOT=$PWD
leeway build -c adapters/dmhc.yaml --raw raw --out artifacts
pip install -q --disable-pip-version-check playwright pytest
python -m playwright install chromium
PORT=$(python -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
python -c "import uvicorn; from leeway.server import create_app; uvicorn.run(create_app(), host='127.0.0.1', port=$PORT, log_level='warning')" &
server=$!
for _ in $(seq 1 60); do curl -sf "http://127.0.0.1:$PORT/health" >/dev/null && break; sleep 1; done
status=0
BASE_URL="http://127.0.0.1:$PORT" python -m pytest -q browser || status=$?
kill "$server"
deactivate
[ "$status" = 0 ]
