# ci-tools: java
gradle --no-daemon installDist
PORT=18473 build/install/agent-action-gate/bin/agent-action-gate &
server=$!
docker run --rm -i --label "$label" --network host mcr.microsoft.com/playwright/python:v1.47.0-noble \
  bash -c 'pip install -q playwright==1.47.0 >/dev/null 2>&1; python3 -u -' < walk.py
kill "$server"
