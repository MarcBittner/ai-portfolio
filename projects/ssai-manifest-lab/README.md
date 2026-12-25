# Video ad insertion playlist lab

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

When a streaming service puts ads into a live stream, small mistakes in the list of video pieces can
make players stall. This app builds such lists for each viewer, checks them for known mistakes and
explains what it found.

There is no live demo for this project. Run it on your own machine with the commands below.

The streams, viewers and incidents are invented. No video is served.

![A playlist with an ad break and a codec finding](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ssai-manifest-lab/docs/main.webp)

## Try it

1. Open the page. **Break it** is already set to serve an HEVC creative into an H.264 stream. Press **Inject and lint**. The finding SSAI-04 names the creative.
2. Press **Ask the model to explain**. Without a model gateway you get fixed text built from the findings, and it is labelled as such.
3. Open "2. Peak load" and press **Run peak load**. A table compares building playlists with and without a shared cache, and counts sequence errors.
4. Open "3. Ladder and cost" to see which video quality levels are dropped and the delivery cost saved.
5. Open "5. Eval" and press **Run eval**. Then pick one rule under **Switch off** and run it again: the gate fails.

## Screens

| Screen | What it does |
|---|---|
| Session manifest | Builds one viewer's playlist, injects a chosen defect and lists the findings |
| Peak load | Replays many viewers refreshing through a pool of workers |
| Ladder and cost | Finds quality levels that add too little to be worth sending |
| Triage | Picks a likely cause for a playback incident from its numbers and the linter findings, or declines to |
| Eval | Scores the rules against injected defects and clean playlists |

## How the AI is kept honest

- **Code decides, the model words.** The linter and the triage rules produce the findings and the cause before a model is asked. The model is asked for a short note about them.
- **A new reply is checked before it is shown.** It is dropped if it cites no id in square brackets, or cites a bracketed id in the finding style that the code did not produce. An accepted note is cached, so a later run may show numbers from an earlier one.
- **No model is needed.** If no gateway is set, or a new reply is rejected, the page shows fixed text in place of a note, with a label saying it is fixed text.
- **Triage may decline.** Decode errors with no matching codec or frame rate finding are not blamed on the ads. The sample incidents are scripted.

![The triage screen declining to blame the ads](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ssai-manifest-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Go HTTP server]
  S --> P[Playlist builder and linter]
  S --> T[Triage rules]
  P --> N[Note writer with reply check]
  T --> N
  N -.-> G[Optional model gateway]
```

## Stack

| Part | Choice |
|---|---|
| Server | Go standard library |
| Page | One HTML file with its script, built into the binary |
| Model | A gateway with a chat completions interface, if one is set |
| Packaging | One Dockerfile |

## Run it

Needs Go 1.22 or newer, and a C compiler for the tests.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/ssai-manifest-lab
./run.sh test
./run.sh eval
./run.sh serve   # then open http://localhost:8080
```

Set `LLM_GATEWAY_URL` to get model-written notes.

## Technical details

**Playlists.** A live list holds up to eight segments. Each 120 second cycle has 90 seconds of content and a 30 second ad break. A group of ads that is too long is cut to the break, and one that is too short is padded with filler. Ad break markers are written as text tags. Binary ad cue messages and the DASH format are not produced.

**Rules.** The eight rules cover a missing discontinuity mark, a segment too long, a wrong break length, codec, frame rate, a missing end of break, a sequence number going backwards, and no ad at the content's resolution.

**Limits.** The peak load button refuses a second run while one is going, and a run is capped at 5,000 viewers. Quality scores and viewer shares are invented inputs.

**Tests.** The test command runs the Go tests with the race detector. The eval command exits with an error when a gate fails.
