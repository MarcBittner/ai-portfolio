# ssai-manifest-lab

![clean playlist with the ad break shaded](docs/screenshot.png)

A small Go service that builds the live video playlists a streaming service hands each viewer, stitches ads into them server-side, and catches the defects that make players stall or crash. An AI step writes the on-call note; code decides the facts and checks every number and id the model quotes.

Live: https://ssai-manifest-lab.demo.tanglement.ai

## Try this (about three minutes)

1. **Open the page.** It starts on a clean per-session playlist. The shaded lines are a 30-second ad break stitched in between content segments, with the discontinuity and cue markers players need. Switch the device to `mobile` and the master playlist loses the 1080p rungs.
2. **Break it.** Pick "Serve an HEVC creative into an H.264 stream" and press *Inject and lint*. The linter names the rule (`SSAI-04`) and the creative. Try the others: a dropped discontinuity, a 6.6 s segment, a pod that runs past the cue-out. A 6.4 s segment is legal and must not be flagged.
3. **Ask the model to explain.** The note must cite the finding ids the code produced. A reply that cites an id or states a number the code did not produce is thrown away and a deterministic text is shown instead, labelled as such. The page also says which model tier answered.
4. **Peak load.** Thousands of viewers refreshing at once, through a goroutine worker pool, with and without a shared sharded cache. Both runs check that no session's media sequence ever moves backwards.
5. **Ladder and cost.** Which encode rungs buy less quality than a viewer can notice, and what dropping them saves on CDN transfer.
6. **Triage.** Four playback incidents; code picks the cause or abstains. INC-4 has decode errors but a clean linter, so the answer is "not the ads".
7. **Eval.** Per-rule scores, clean controls, and a switch that turns one rule off so you can see the gate fail.

## Why it is built this way

Live video breaks in the seams: where the ad starts, where the content comes back, when a refresh races another. Those rules are exact, so code owns them and a linter checks every playlist before a player sees it. The model is used where wording helps, on a note for a person, and it is boxed in: it may only repeat what the code found. The data is synthetic.

## Run it

```
./run.sh serve   # http://localhost:8080
./run.sh eval
./run.sh test
```

Set `LLM_GATEWAY_URL` to use the shared model gateway; without it the notes are deterministic text and say so.

## Technical details

- **Stack:** Go 1.22, standard library only. One container (distroless, non-root), `$PORT`, `GET /health`, in-memory state.
- **Playlists (`internal/hls`):** live HLS media playlist with an 8-segment sliding window of 6 s segments. Every 120 s cycle holds 90 s of content and a 30 s break. The ad pod is chosen per session by hash, sliced into 5 s segments, trimmed to the break if it overruns and padded with slate if it falls short. Media and discontinuity sequence numbers are computed in closed form from the cycle number, so a refresh at any time yields consistent numbers. Markers are `EXT-X-CUE-OUT/-CONT/-IN`, `EXT-X-DISCONTINUITY` and `EXT-X-DATERANGE`; SCTE-35 binaries and DASH output are not generated, and no media is served.
- **Linter:** eight rules (`SSAI-01..08`): missing discontinuity, segment longer than target (using the HLS rounding rule), pod length against cue-out, codec mismatch, frame-rate mismatch, missing cue-in, media sequence regression between refreshes, no ad variant at the content resolution. `Inject` produces one defect per rule plus a legal near-miss.
- **Concurrency (`internal/load`, `internal/hls/cache.go`):** a producer feeds a bounded channel; N workers build and render, record latency and check per-session sequence monotonicity. The cycle cache is 16 shards of `RWMutex` maps with a double-checked insert. The tests run under `-race`. Absolute rates depend on the host; the demo container has 1 CPU.
- **Ladder (`internal/ladder`):** walks rungs upward, drops a rung when its VMAF gain over the last kept rung is below the threshold, assumes its viewers move down, and prices transfer with Kahan-summed floats. VMAF values and the viewer mix are synthetic inputs, not measurements.
- **Triage (`internal/triage`):** ordered rules on cohort numbers and lint ids; abstains when no rule holds. 24 generated incidents (seeded, with borderline cases) plus the four samples are scored per class. Labels are injected by the generator, so this checks the rules against noise, not against real incidents.
- **Model path (`internal/llm`):** shared gateway, OpenAI-compatible; one retry loop for queue-full replies, a per-visitor hourly allowance, answers cached. `Validate` rejects any reply with a number not in the facts, a cited id not produced by code, or no citation.
- **Eval:** `./run.sh eval` exits non-zero when any gate fails; CI runs `gofmt`, `go vet`, `go test -race` and the eval.
