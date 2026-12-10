# Telecommand fuzzing gate

An attacker's test that runs on every release of a spacecraft command parser, so a weakness is found
before the release ships and stays found afterwards.

Live: https://telecommand-fuzz-gate.demo.tanglement.ai

The spacecraft is simulated and its six defects are planted on purpose. Nothing here talks to real
hardware, ground stations or radios.

## What it does

- **Fuzzes the uplink.** It knows the frame format, so its test cases get past the checksum and reach
  the command handlers.
- **Shrinks every crash** to a short reproducer you can replay with one command.
- **Chains weaknesses.** A defect that needs the ground station's signing key is retried from a bare
  radio on top of the authentication bypass, and the chain is shown only if it runs.
- **Gates the release.** Every old reproducer is replayed against the new release. A refactor that
  brings a bug back is blocked.
- **Lets a model plan the next run.** The model picks which fields to mutate hardest. Code checks the
  plan and keeps it only if it beats uniform mutation.

## Try it (about 3 minutes)

1. Open the page. Release 1.0 is fuzzed on load and blocked.
2. Press **Replay it** on a crash, then **Approve and file ticket**.
3. Read the attack paths: radio, no key, to flight software memory.
4. Click **Release 1.2**. The old attitude mode crash is back after a refactor, so it is blocked.
5. Click **Release 1.3**. It passes.
6. Press **Ask the model to plan**, then **Try a bad plan**.
7. Press **Run the evaluation**.

## Run it locally

    ./run.sh                     # http://localhost:8080
    pip install -e ".[dev]" && pytest -q
    python -m tcfuzz.evaluate    # exits 1 if a planted defect is missed or a clean release is flagged

## Why it is built this way

Code decides what counts as a crash; the model only suggests where to look. A release gate has to give
the same answer twice, so the fuzzer is seeded and the gate works with no model at all.

## Technical details

| Part | File | What it does |
|---|---|---|
| System under test | `src/tcfuzz/target.py` | Frame parser in four releases: framing, CRC-16, truncated HMAC-SHA256, sequence check, mode and table commands, segmented upload |
| Fuzzer | `src/tcfuzz/fuzzer.py` | Structure-aware, coverage-guided mutation, one finding per defect, delta-style minimization, unsigned chain execution, random-byte baseline |
| Release gate | `src/tcfuzz/gate.py` | Replays earlier reproducers, fuzzes, returns BLOCK or PASS |
| Planner | `src/tcfuzz/planner.py` | Model or keyword plan, schema validation, measured against uniform mutation over five seeds |
| API and page | `src/tcfuzz/api.py`, `static/index.html` | FastAPI, state in memory |

Frame layout: `sync(2) flags(1) apid(1) seq(2) length(2) body tag(4) crc16(2)`.

Planted defects: trusted length field, unchecked mode index, table write overflow, maintenance flag
that skips authentication, replayed sequence numbers, uncapped segment reassembly.

Crash oracles are explicit invariants in the simulated parser. Against a real C or Rust target the same
loop would use sanitizers and a hardware or emulator harness; this demo does not include one. Tactic
labels borrow SPARTA's tactic names and are not a technique-level mapping.

The model is reached through a shared gateway (`LLM_GATEWAY_URL`). Without it, keyword rules plan the
run and the page says so.
