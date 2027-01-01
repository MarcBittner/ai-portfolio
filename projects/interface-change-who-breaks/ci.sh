# The rule check is the real buf command, so the tests need it on PATH.
GOBIN="$scratch/bin" go install github.com/bufbuild/buf/cmd/buf@v1.76.0
export PATH="$scratch/bin:$PATH"
ci_default
