# Find swapped speakers before a dataset is cut

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://speaker-swap-dataset-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

Software that writes down therapy sessions sometimes swaps the two speakers partway through. The
expert's code then sits on the wrong person, and a model learns that a clinician's question is a
patient's disclosure. This app listens to the recording, finds the swapped turns, works out which
codes fall away, and refuses to cut a new dataset version until that is dealt with.

**Live demo: [speaker-swap-dataset-gate-demo.tanglement.dev](https://speaker-swap-dataset-gate-demo.tanglement.dev)**

All sessions, people and codes are invented. The voices are computer speech.

![Session S-202: the transcript and the recording disagree from turn 8 to turn 15](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/speaker-swap-dataset-gate/docs/screenshot.png)

## Try it

1. Open the page. Session S-202 is shown, with 8 turns outlined in red. Under **What a model learns from v7**, press play on both lines. The first is called the participant, and you hear the clinician.
2. Press **Repair all of them**. The speakers are put right, and the touched turns move to **Judge the touched turns**. Under **Cut v8** the page says **v8 cannot be cut yet**: two codes fall under the floor of 4 training examples.
3. Press **Fill in the sample answers for** S-202, or judge its 8 turns yourself. The refusal goes away.
4. Press **Cut v8**. You get a content name, the changes, a warning about the test split, and a data note.
5. Under **Plant a swap**, pick a session and two turns, and press **Swap the names**. The page counts what the check found, missed and flagged by mistake.

## What it does

| Part | What it does |
|---|---|
| Sessions in v7 | Two strips for each session: who the transcript names, and whose voice is in the recording |
| Ways out | Compares repair, labelling again and leaving out by rows kept and expert minutes |
| Judge the touched turns | Plays each turn and offers the codes that fit its speaker |
| Cut v8 | Counts each code before and after, gives the reasons for a refusal, and saves the rows and a manifest |
| Check your own recording | Takes a WAV and a CSV or JSON transcript, and saves a corrected transcript |

## Why it is built this way

- **The voice check is not told who the transcript names.** It gets the times of the turns and sorts them by pitch and sound of the voice. In the tests it met 367 planted swaps and let no wrong turn through. Those are clean computer voices; real calls are harder.
- **It says when it does not know.** Two voices that sound too alike are left for a person to decide. The bar sits above the highest score one single speaker reached in the samples.
- **A turn without a code is not a negative example.** If its speaker changes, no expert has read it as that person's words. It is held back until someone does, and the manifest lists it.
- **Words alone do not rename anybody.** When a whole session looks reversed, the app plays both voices and asks who the clinician is.
- **A rare code can block the version.** Repair can take away the examples that matter most. The floor is one number for training, and it does not look at the test split.

![After the answers: version v8 with its content name, the counts for each code and the warning about the test split](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/speaker-swap-dataset-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, keeps the visitor's choices] -->|choices with each request| F[FastAPI]
  W[Recordings] --> V[Voice check in NumPy]
  T[Transcripts and codes] --> G[Gate rules]
  F --> V --> G
  G -->|refusal, or rows and manifest| B
  G -->|counts only| N[Data note: rules, or a language model]
  N --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Voice check | NumPy: pitch, spectrum shape and a two-voice clustering that sets a third voice aside |
| Page | JavaScript and CSS without a build step |
| Data note | Fixed rules, or a chat model at `LLM_GATEWAY_URL` |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/speaker-swap-dataset-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m uvicorn swapgate.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server keeps no choices and no uploads. A visitor's choices live in their own browser. The note model gets counts, code names and session numbers, and no transcript text.
- **Data note:** numbers in a model's note are compared with the counts, and a note that fails is replaced by fixed rules. The wording is not checked. The page says which of the two wrote it.
- **Content name:** a SHA-256 hash of the sorted rows, shortened to 12 characters.
- **Uploads:** WAV up to 5 minutes and 6 MB, at most 200 turns. The page lists what it assumed about columns and times.
- **Sample data:** `tools/make_sample.py` writes the recordings and the faulty transcripts.
- **Limits:** the voice profile is written by hand, not a trained speaker model. Overlapping speech is not separated. Turns with under half a second of voiced speech are not measured.
- **Not included:** speech recognition, sign-in, cloud storage and a scheduler.
