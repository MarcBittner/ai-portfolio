#!/bin/sh
nats-server -a 127.0.0.1 -p 4222 -js -sd /tmp/jetstream &
exec uvicorn convoygate.api:app --host 0.0.0.0 --port "${PORT}"
