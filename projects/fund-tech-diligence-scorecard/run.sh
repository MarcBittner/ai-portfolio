#!/usr/bin/env bash
# Serves on http://localhost:${PORT:-8080}; set LLM_GATEWAY_URL for the model steps.
cd "$(dirname "$0")" && PYTHONPATH=src exec uvicorn ftds.api:app --port "${PORT:-8080}"
