# ci-tools: node
# The page, then every Rust test in release mode, then clippy, which the usual steps do not run.
ci_default
cargo clippy --version >/dev/null 2>&1 || rustup component add clippy
cargo clippy --release --all-targets --locked -- -D warnings
