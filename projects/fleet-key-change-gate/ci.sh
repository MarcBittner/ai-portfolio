# ci-tools: go node
# The page's test runs the real WebAssembly build, so that is made first.
sh web/wasm.sh
ci_default
