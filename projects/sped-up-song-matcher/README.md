# Sped-up song matcher: can a program still name the tune?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sped-up-song-matcher.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/)

Fans speed songs up and change their key. Whoever owns a song still needs to be named. This page changes
a tune as you ask, then shows which of two programs can still say which tune it is.

**Live demo: [sped-up-song-matcher.demo.tanglement.ai](https://sped-up-song-matcher.demo.tanglement.ai)**

All tunes are made up by a program and played by a small synthesizer. No real song is used.

![The page with the two answers and the grid of results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sped-up-song-matcher/docs/screenshot.png)

## Try it

1. Leave **Tune** on Tune 1, **Speed** at 100% and **Key** not changed. Press **Ask both**. Both programs say "Says Tune 1: right".
2. Move **Key** to 2 half tones up and press **Ask both**. Play the changed tune. The fingerprint now reads "Names no tune". The network is still right.
3. Move **Speed** to 125% and press **Ask both**. Same result, on a shorter, faster tune.
4. Pick Tune 8, set **Speed** 100% and **Key** not changed, and press **Ask both**. Now the fingerprint is right and the network names no tune.

**Show me how, in 4 steps** walks through this on the page. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Sliders | Speed from 80% to 125% in steps of 5, key from 4 half tones down to 4 up |
| Answers | Both sounds to play, the tune each program names, its score and the score it needed |
| How often each one is right | For each of 90 settings, how many of 20 tunes each program named correctly |

Over all 1800 copies (90 settings of 20 tunes) the fingerprint was right 153 times and the network 1518 times. With the key
changed, the fingerprint was right 0 times. With nothing changed, it was right on 20 of 20 tunes and the
network on 17. These counts come from [data/results.json](data/results.json).

## How the AI is kept honest

- **One rule for both.** A program names a tune only if its score beats a bar. The bar is the score a wrong tune beats in 1 of 100 cases on 20 separate checking tunes.
- **Tunes are kept apart.** Training, checking and asked-about tunes come from three seed ranges that share no number. A test fails if they overlap.
- **Both hear what you hear.** Each program listened to the very MP3 file that the player plays.
- **Losses stay on the page.** The grid is counted from every clip's answer, including where the fingerprint does better.
- **The limit is stated.** The network learned from tunes made by the same program and changed with the same tool. Real recordings are much harder.

![One tune where the two programs disagree](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sped-up-song-matcher/docs/detail.png)

## Who runs it this way

- Naming a recording by its fingerprint is how AcoustID works. It uses [Chromaprint](https://acoustid.org/chromaprint), and its [front page](https://acoustid.org/) says Chromaprint is optimized for matching near-identical audio. This app compares fingerprints with the matching function of its Python library, pyacoustid, not with the AcoustID web service.
- Learning a fingerprint that survives changes is published research: [Neural Audio Fingerprint](https://arxiv.org/abs/2010.11910). That work simulates noise and room effects. This app borrows its contrastive training and trains for speed and key instead.

## Architecture

```mermaid
flowchart LR
  S[synth.py: made-up tunes] --> R[Rubber Band via ffmpeg]
  R --> T[train.py: PyTorch network]
  R --> C[record.py]
  T --> C
  F[Chromaprint fpcalc] --> C
  C --> D[(results.json and sound packs)]
  D --> A[FastAPI and judge.py]
  B[Page] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Network | PyTorch, about 490,000 weights, trained on a processor |
| Sound | ffmpeg with Rubber Band, MP3, Chromaprint, pyacoustid |
| Tests | pytest, ruff |
| Container | Docker, without PyTorch |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/sped-up-song-matcher
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m songmatch
```

Then open http://localhost:8080.

To rebuild the network, sounds and results you also need ffmpeg with Rubber Band and MP3, and `fpcalc`.
Install with `pip install -e ".[train]"`, then run `python train.py` and `OMP_NUM_THREADS=1 python record.py`
inside `training/`. This takes about half an hour on four cores.

## Technical details

- **Privacy:** no sign-in, nothing stored about visitors, no outside calls.
- **Limits:** only recorded settings can be asked. The fingerprint had clips of 6 to 10 seconds, which is short for it.
- **Data:** 2,000 training tunes, 20 checking tunes and 20 asked-about tunes, all from [training/synth.py](training/synth.py).
- **Tests:** the judging rule, the counts, unknown settings and the sound files.
- **Assumption:** the task is to name a changed tune among known ones, not to make music.
- **Left out:** uploads, real songs, voice separation, music generation and any language model.
- **Main choice:** answers are recorded at build time, so the container stays small. Not taken: running the network live.
- **Ten times the size:** 200 tunes need a fast nearest-match search and a new bar, since more tunes mean more chances to be wrong.
- **People's data:** none is held. The tunes have no owner outside this project. Real songs would need each owner's consent before any training.
