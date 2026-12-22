# ci-tools: node
# The tests run the contract on a real local chain.
mkdir -p .anvil
curl -sSfL https://github.com/foundry-rs/foundry/releases/download/v1.3.6/foundry_v1.3.6_alpine_"$(dpkg --print-architecture)".tar.gz | tar -xz -C .anvil anvil
export ANVIL_BIN="$PWD/.anvil/anvil"
ci_default
