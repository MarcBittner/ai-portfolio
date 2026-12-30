# Follow-through desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://follow-through-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

Turns a rough leadership note into a work list, shows what is stuck, writes the brief and the
follow-ups, and ranks repeated chores by how fast automating them pays back.

**Live demo: [follow-through-desk.demo.tanglement.ai](https://follow-through-desk.demo.tanglement.ai)**

The team, the note and the chore log are made up. The demo sends nothing.

## Try it

1. Press **Take the tour**, or read the sample note and the work list under it.
2. Each task shows the line it came from. Lines that are not work are listed too.
3. Give the vendor agreement an owner. The blockers, the brief and the drafts change.
4. Approve a message, then press **Show what would be sent**. Change that person's work and the approval is withdrawn.
5. Change the hours in the chore log to see which automation comes first.

## How it decides

- Tasks, owners, dates, blockers and every figure come from rules in `src/desk`, with no model.
- **Ask a model** is a second reading. A task it proposes is kept only if the words it cites are in the note.
- The rules read English names, weekdays and dates; a sentence they cannot read is listed as background.

## Run

    pip install -e ".[dev]"
    pytest
    uvicorn desk.main:app --port 8080
