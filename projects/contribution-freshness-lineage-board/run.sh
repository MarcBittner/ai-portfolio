#!/usr/bin/env sh
# Needs Docker; open http://localhost:8080
cd "$(dirname "$0")"
docker build -q -t contribution-board . && docker run --rm -p 8080:8080 -e LLM_GATEWAY_URL="${LLM_GATEWAY_URL:-https://llm-gateway.demo.tanglement.ai}" contribution-board
