# Speech to text: is a smaller model quick enough?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://speech-to-text-delay-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![ONNX Runtime](https://img.shields.io/badge/ONNX_Runtime-005CED?logo=onnx&logoColor=white)](https://onnxruntime.ai/)
[![Whisper tiny.en](https://img.shields.io/badge/model-Whisper_tiny.en-555555)](https://huggingface.co/onnx-community/whisper-tiny.en)

Live speech must become text before the pause gets awkward. This page shows whether a smaller copy of a
speech model is quick enough, and what it gets wrong.

**Live demo: [speech-to-text-delay-check.demo.tanglement.ai](https://speech-to-text-delay-check.demo.tanglement.ai)**

The speech is public recordings of people reading books. The small spread between speakers' endings is made up.

![The verdict and the table for four speakers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/speech-to-text-delay-check/docs/screenshot.png)

## Try it

1. Leave **4** people and a wait of **1.0 s**. Press **Find the way to serve it**. The first line says to take the 8-bit copy in batches: the slowest in a hundred waits 0.82 s and it gets 5.2 words in a hundred wrong.
2. Move the wait slider to **0.5 s**. The answer becomes "None of the four is quick enough".
3. Choose **1** person and move the slider to **2.0 s**. The full-size model, one sentence at a time, now wins with 5.0 wrong words in a hundred.
4. Scroll to **Hear ten of the recordings**. Play one and read what each way wrote, with wrong words marked. **Reset sample data** brings back the first visit.

**Show me around** walks through it in four steps.

## What it does

| Part | What it does |
|---|---|
| Verdict | Among the ways under your wait: fewest wrong words, then shortest wait |
| Table and findings | Waits, wrong words, size, and plain sentences from the same numbers |
| Recordings | Ten clips, what was said, and what each way wrote |

## What came out

On 4 virtual cores of an ordinary processor, 200 sentences, 800 timed waits per cell:

The shortest slowest-in-a-hundred wait was 0.29 s for 1 person (8-bit, one by one), then 0.45 s, 0.82 s and 1.48 s for 2, 4 and 8 (8-bit, in batches).
The full-size model gets 5.0 words in a hundred wrong, the 8-bit copy 5.2 to 5.6. The copy is 61 MB against 152 MB.
Batching helps the slowest waiter but makes the typical wait longer at 4 and 8 people.

## Who runs it this way

- [MLPerf Inference rules](https://github.com/mlcommons/inference_policies/blob/master/inference_rules.adoc), a public benchmark standard: its server test is judged at the 99th percentile, the slowest one in a hundred. Its requests arrive at random over time; ours arrive a moment at a time, so the numbers are not MLPerf results.
- [ONNX Runtime's quantisation page](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html): recommends dynamic quantisation for transformer models, and warns that 8 bits can be slower on processors without instructions for them. This processor has them (VNNI).

## Why it is built this way

- **Every time is kept.** `results/measurements.json` holds each single wait, each text written, the processor, the versions and the date.
- **Waiting counts.** One by one, a speaker waits for those ahead. In batches, everyone waits until the last has finished. `serve.py` does both.
- **Like for like.** The same sentences, arrivals and 4 threads for all four ways. The order rotates over 4 rounds, and warm-up runs are thrown away.
- **Wrong words the usual way.** Both texts are tidied with Whisper's English normaliser, then scored by word error rate.
- **Batching can change the words.** The 8-bit copy scales numbers over the whole batch, so a sentence's neighbours affect its text. The page counts each batch size separately.

![A recording with each way's wrong words marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/speech-to-text-delay-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  S[LibriSpeech clips] --> M[measure.py]
  W[Whisper tiny.en in ONNX] --> M
  M --> R[(measurements.json and ten MP3 files)]
  R --> A[FastAPI and verdict.py]
  A --> B[Browser]
```

## Stack

| Layer | Choice |
|---|---|
| Measuring | Python 3.11, ONNX Runtime, Transformers, jiwer |
| Serving | FastAPI, uvicorn, plain HTML and JavaScript |

## Run it

Needs Python 3.11. The page alone:

```bash
pip install -e . && python -m sttdelay     # http://localhost:8080
```

To measure again, also install ffmpeg and have 1 GB of disk and an idle machine. It took 50 minutes here.

```bash
pip install -r requirements-measure.txt && python measure.py
```

Tests: `pip install -e ".[dev]" && pytest -q`.

## Technical details

- **Privacy:** no sign-in, no cookies, no uploads, no microphone. Your choices stay in your browser.
- **Limits:** one machine, a virtual one; read-aloud English only; clips over 30 seconds are left out; no queue carries over between moments.
- **Data:** [LibriSpeech](https://www.openslr.org/12) test-clean, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), 200 sentences drawn with seed 2026. The ten clips are converted to MP3. Model licence Apache-2.0.
- **Own step:** quantising the decoder stored one large table twice over; `measure.py` keeps one. That cut the copy from 81 MB; 40 sentences gave the same text.
- **Tests:** timing rule, percentile, verdict, word marks, decoding on a stand-in, and the recorded counts.
- **Assumption:** speakers' sentences end within 100 ms of each other.
- **Left out:** translation, voice cloning, live audio, graphics cards, fine-tuning and distilled models.
- **Choice:** recorded measurements, not a live model. A shared host would time its other visitors.
- **At ten times the size:** arrivals would be random over time and batches would need a longest fill wait.
- **People's data:** voices are personal data. Ten public clips are kept with the app, credited under CC BY 4.0, with no names shown and no attempt to tell who spoke.
