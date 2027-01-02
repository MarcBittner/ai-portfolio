#!/bin/sh
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
exec python -m faultpart
