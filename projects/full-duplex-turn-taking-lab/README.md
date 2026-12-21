# full-duplex-turn-taking-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A small streaming speech-stack workbench for live phone calls: when should a voice agent start talking, when must it stop, and how do you prove a change made live calls better rather than just a benchmark? A turn detector and barge-in handler run frame by frame (20 ms) over simulated calls from a debt-servicing style conversation: the caller answers cleanly, pauses to find an account number, trails off with "and...", says "mm-hm", coughs, or really interrupts. Every call has a ground-truth label, so latency, cut-ins, false stops and missed interruptions are measured, per situation, and a release gate decides whether a configuration may ship. The audio front end (voice-activity and sentence-complete scores) is simulated and labelled as such; the decision logic, metrics and gate are real code. Nothing here is a real person or call.

**Live demo:** https://full-duplex-turn-taking-lab-demo.tanglement.ai

## Try it (about three minutes)

1. Choose **mid-sentence pause** with the baseline settings and run it: the agent starts talking while the caller is still looking for a number. Switch to **tuned**: it waits, then answers about 650 ms after the caller truly finishes.
2. Choose **trailing filler** and compare baseline and tuned, then **mm-hm backchannel** with tuned and **eager**: eager stops talking for a "mm-hm".
3. Choose **real interruption**: the agent stops a few hundred milliseconds after the caller starts, and the page says how many.
4. In section 2, evaluate baseline, tuned and eager over all 72 calls. Baseline and eager are BLOCKED on named gate metrics (cut-in rate, false-stop rate, worst situation); tuned ships.
5. In section 3, change codebooks per frame and chunk size: bits per second and reconstruction error move one way, time to first audio the other.

## Why it is built this way

- Averages hide the failures callers notice. The gate checks the worst situation, not only the mean, and has separate limits for cutting in, stopping for noise, and missing a real interruption.
- Endpointing is a trade: waiting longer is safer and slower. The tuned setting waits longer only when the sentence looks unfinished, so clean turns stay fast.
- Barge-in needs a minimum speech run to ignore "mm-hm" and coughs, and that run is added to stop latency. The lab shows both costs together.
- Results are deterministic (seeded), so a regression in a threshold shows up as a failing test.

## Technical details

- Python 3.11, FastAPI, one static page, no database, 128 MB container as non-root on `$PORT`, `GET /health`.
- `calls.py`: seeded generators for six call situations as (voice score, sentence-complete score) frames with segment labels, true end of turn and agent speaking window.
- `turn_taking.py`: per-frame state machine. Endpoint after `endpoint_ms` of silence, extended by `incomplete_extra_ms` while a smoothed completeness score is below threshold; barge-in after `barge_ms` of continuous speech while the agent speaks; reply start adds a jittered model time and the first audio chunk. Metrics: p50/p95 reply latency, cut-in rate, false-stop rate, missed-interruption rate, p95 stop latency, worst-situation accuracy. Gate limits are in `GATE`.
- `codec.py`: residual vector quantizer with random, untrained codebooks over synthetic 8-dimensional frames at 50 frames/s. A stand-in to show bitrate, error and chunk-latency trade-offs, not a neural codec.
- Endpoints: `/api/meta`, `/api/run`, `/api/eval`, `/api/codec`. Tests: `tests/test_core.py`.
