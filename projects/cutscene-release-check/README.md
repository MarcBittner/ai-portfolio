# Cutscene release check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cutscene-release-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

AI-generated takes can look finished and still drop a character's coat, run long, or carry a line
nobody can read in time. This tool checks each take of a story episode before release and says what
an edit can repair and what needs another take.

The episode, characters and measured values are made up. No video is played and no model is called.

**Live demo: [cutscene-release-check.demo.tanglement.ai](https://cutscene-release-check.demo.tanglement.ai)**

## Try it

1. Press **Start the guided tour** and keep pressing **Next**.
2. Or choose takes and fix shots yourself until the release opens, then export the edit list.
3. Paste your own SRT captions and see which ones read too fast or overlap.

## How it works

- Six checks per shot, decided by code: cast continuity against a character sheet, length against the
  storyboard beat, picture size and frame rate, loudness, caption reading speed, vertical framing.
- Safe fixes change trim, gain and crop only. The take and the words stay with the editor.
- Two prompt versions are compared shot by shot: what the new one repairs, what it breaks, and the
  cost per passing shot.
- A release exports as a CMX3600 edit list and an SRT file.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn cutcheck.api:app --app-dir src --port 8080
```
