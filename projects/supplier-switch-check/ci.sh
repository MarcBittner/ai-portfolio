# ci-tools: node python
# The command line tests of the Python side call the built importers, and the API tests start the Python side.
npm ci --no-audit --no-fund
npm run build
export PYTHON="$scratch/v/bin/python"
ci_default
