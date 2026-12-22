# ai-tool-lesson-studio

![ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)
![python](https://img.shields.io/badge/python-3.11-blue)
![fastapi](https://img.shields.io/badge/FastAPI-009688)

Teaching people to use an AI tool is only as good as the testing behind it. This studio runs a tool on everyday work (meeting notes, a customer reply, a release note), scores each answer with plain code checks, and writes the practical lesson, the newsletter item and the video script from that record only. Failures become the "where it broke" section, and every piece ends with how to check the result yourself.

**Live:** https://ai-tool-lesson-studio-demo.tanglement.dev (synthetic inputs only; it may take a moment to wake).

## Try this (about 3 minutes)

1. Pick *Turn meeting notes into action items* and press **Load all sample outputs**, or run the live model on each input, or paste answers from the tool you want to test.
2. Press **Build lesson from these results**. One sample invents a due date: see it fail, then see it listed under *Where it broke*.
3. Under the newsletter item, press **Add a hype sentence**, then **Check claims**. Absolute words, numbers the tests never produced and unmeasured time savings are flagged.

## Why it is built this way

- The pass or fail is code, not a model grading itself, so a reader can see why each answer passed.
- The lesson states how many inputs were tested and where each answer came from: live model, hand-written sample or pasted.
- The claim check only flags what the record cannot support. It does not certify that the rest is true.

## Technical details

- Python 3.11, FastAPI, one static HTML page. `data.py` holds the workflows and checks, `engine.py` scores, writes the three pieces and checks drafts, `llm.py` is the client for a shared free model gateway (`LLM_GATEWAY_URL`; without it, use samples or paste).
- Stateless: nothing you paste is stored.
- Run locally: `pip install -e '.[dev]'`, then `PYTHONPATH=src uvicorn lessonstudio.api:app --port 8080`.
- Tests: `pytest`. Container: `Dockerfile`, listens on `$PORT`, `GET /health`.
