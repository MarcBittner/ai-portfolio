# Claims behind the README

- 20,000 damaged replies | tests/test_gate.cpp, the loop over `rng`
- five second limit | src/server.cpp `serve_one`
- "applies all of them or none" | src/engine.cpp `run`, asserted on `half` in tests/test_gate.cpp
- Records without content | src/engine.cpp `Step`. A refused unknown tool or field name is shown, cut to 40 bytes.

## Run

Tests under AddressSanitizer and UndefinedBehaviorSanitizer and the static build ran in Docker on debian bookworm.
They failed with the locked-layer check removed. The host commands under Run it and a macOS build were not run.

## Pictures

Taken from the live address with headless Chromium.
