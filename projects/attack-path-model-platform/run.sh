#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHONPATH=src exec uvicorn attack_path_platform.web:app --port "${PORT:-8080}"
