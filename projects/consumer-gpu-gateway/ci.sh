# ci-tools: python
# Pingora's zlib build needs cmake, which the runners do not have.
if ! command -v cmake >/dev/null; then
  python3 -m venv "$scratch/cmake"
  "$scratch/cmake/bin/pip" install -q cmake
  export PATH="$scratch/cmake/bin:$PATH"
fi
ci_rust
