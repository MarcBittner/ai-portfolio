# ci-tools: node
# The page, every Rust test in release mode, and next to them clippy, which the usual steps do not run.
cargo clippy --version >/dev/null 2>&1 || rustup component add clippy
mkdir -p target
CARGO_TARGET_DIR=target/clippy cargo clippy --release --all-targets --locked -- -D warnings >target/clippy.log 2>&1 &
clippy=$!
trap 'kill $clippy 2>/dev/null || true' EXIT
ci_default
wait $clippy || { cat target/clippy.log; exit 1; }
