# Build incident desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://build-incident-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A remote build failed for a customer. This reads the Bazel output, names the likely cause and whose side it is on,
writes the handover note for the next region, and shows which problems keep coming back.

**Live demo: [build-incident-desk.demo.tanglement.ai](https://build-incident-desk.demo.tanglement.ai)**

All customers, tickets, logs and dates are made up.

## Try it

1. Press **Guided tour**, or a sample log.
2. Read the cause, the lines it rests on and what to run next. **Not in the rules** shows the app saying it does not know.
3. Press **Write the handover note**. It is refused: INC-42 has no owner.
4. Give INC-42 an owner, a next step and an update time, and write it again.

## How it works

- `triage.py`: ordered rules over the log text. The order matters, because a lost cache file or an expired certificate also prints a generic `UNAVAILABLE`.
- `desk.py`: groups tickets by cause, converts the end of the Sydney day into the other regions' time, and refuses a note with a gap.
- `api.py`: FastAPI. Nothing is stored; a pasted log is read and dropped.

The rules are a first reading, not a diagnosis. They know the messages listed in `triage.py` and no others.

## Run it

```bash
pip install -e '.[dev]'
pytest && ruff check .
uvicorn builddesk.api:app --port 8080
```
