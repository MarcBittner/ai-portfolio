# CNC correction loop

A machine drifts: the cutter wears, the frame warms up, a fixture gets knocked. This reads what a CNC program
means to make, proposes an offset correction after each probed part, and waits for a person to decide.

The part, the machine and every reading are made up and simulated. No real machine or company is connected.

**Live demo: [machining-correction-loop.demo.tanglement.ai](https://machining-correction-loop.demo.tanglement.ai)**

## Try it

1. Read the sample program, then the second one: written another way, it gives the same five features.
2. Approve a few corrections on the wearing end mill and read what was learned.
3. Pick the chip on the probe tip and approve up to part 6: it is held.
4. Run the comparison of no correction, cancelling the last error, and physics plus learning.

## How it works

- The reader covers drill cycles G81 and G83 and full-circle bores with G02 or G03, absolute or incremental,
  with or without cutter compensation. Other codes are refused with their line number.
- A proposal is a physics estimate (wear from cutting length, a warm-up curve) plus a smoothed level and trend
  of what that estimate missed.
- A reading more than 0.030 mm from what was expected is held. Approving it needs a reason.
- Limits: the physics constants are assumed, the noise is random, and offsets are shown as plain changes, not
  as controller commands. No language model is used. Nothing is stored on the server.

## Run

```
pip install -e ".[dev]"
uvicorn cncloop.api:app --port 8080
pytest
```
