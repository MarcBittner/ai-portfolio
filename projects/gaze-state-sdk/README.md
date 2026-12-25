# Gaze state: say what a viewer is doing, or say why not

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gaze-state-sdk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![pybind11](https://img.shields.io/badge/pybind11-004488)](https://github.com/pybind/pybind11)

Software that reads attention from eye movements has to cope with very different cameras. A
slow webcam or a long blink can leave too little to go on. This app gives each two second
window either a state, such as reading, or the reason it has none.

**Live demo: [gaze-state-sdk-demo.tanglement.dev](https://gaze-state-sdk-demo.tanglement.dev)**

All recordings are invented. The rules that name a state are illustrative and not validated.

![A recording with its eye trace and one result for each two second window](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gaze-state-sdk/docs/main.webp)

## Try it

1. The page opens on **Lab tracker, 250 Hz, reading**. All 5 windows of two seconds read "reading-like".
2. Under **Camera recording**, choose **Laptop webcam, 30 Hz, reading**. All 5 read "Withheld: sample rate too low".
3. Choose **Headset, 120 Hz, long blinks and dropouts**. The trace has gaps, and 2 of the 5 windows are withheld because too much signal is lost.
4. Under **Client**, choose **Read-only dashboard** and press **Call the API**. It answers "HTTP 403", since that token may not send recordings.
5. Choose **Research app** and press **Call the API** again. It answers "HTTP 200" with 240 samples accepted.

## What it does

| Part | What it does |
|---|---|
| Analyze a recording | Draws the trace and gives each window a state or a reason, with rate, loss, fixations and saccades |
| Call the API as a client | Sends a short test recording with the token of the client you pick |
| API reference | The generated page at `/docs` that lists the API routes |

## Why it is built this way

- **A doubtful window gets a reason and no state.** A window is withheld below 50 Hz, with more than 30% of samples lost, or with no stable fixation. The limit: these thresholds are set by hand. A hole in a recording is not counted as lost signal.
- **Two versions of the signal code run side by side.** A C++ core and a Python reference process each analysis, and for the built-in recordings the page says whether their results match. The limit: a match does not show that the rules are right.
- **Sending samples needs a token with the right scope.** The server checks signature, issuer, audience, expiry and scope. The limit: the demo gives a token to whoever asks, and reading the built-in recordings needs none.
- **Some broken input is turned down.** The core refuses timestamps that do not increase and a recording longer than 10 minutes. The limit: under 1.8 seconds of samples gives no window at all.

![The API turning away a client whose token cannot send recordings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gaze-state-sdk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  G[Invented recordings] --> A
  A --> C[C++ core via pybind11]
  A --> P[Python reference]
  A --> T[Token check]
```

## Stack

| Layer | Choice |
|---|---|
| Signal core | C++ with pybind11 bindings |
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Tokens | PyJWT |
| Page | One static HTML file with plain inline scripting |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and a C++17 compiler.

```bash
cd projects/gaze-state-sdk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn gazestate.api:app --port 8085
```

Then open http://localhost:8085.

## Technical details

- **Method:** a sample that moves faster than 30 degrees per second from a sample that was not lost counts as a saccade, a quick jump of the eye. Within a window, a run of still samples of at least 60 ms counts as a fixation.
- **States:** a mean fixation of 320 ms or more reads as sustained attention. Otherwise 5.5 saccades a second or more read as visual search, and the rest as reading-like.
- **Sessions:** `POST /v1/sessions/analyze` takes from 2 to 20,000 samples.
- **Tokens:** signed with a key made when the server starts, so a restart ends them. The two working clients get tokens that last 300 seconds. The third gets an expired one.
- **Timing:** the times shown are measured on the server that answers.
- **Data:** recordings are made from fixed seeds. Posted samples are analyzed in memory and the app does not store them.
- **Not included:** camera capture, gaze estimation from video, a trained model, a real identity provider or a packaged device library.
