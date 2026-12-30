# Luau Bug Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://luau-bug-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

People who support game creators get the same faults again and again: progress that is not saved,
a button that works on one device only, a server that freezes, a player with endless coins. This
desk reads a creator's Luau script and output, names the likely cause with line numbers, shows a
fix, drafts the reply, and counts which guide page would have answered the waiting reports. When no
rule matches it says so and writes a note for engineering.

The reports are made up. A script is read as text and never run. No AI model is used.

## Try it

1. Press **Guided tour**, or pick a waiting report and press **Find the fault**.
2. Paste your own script, say where it sits, and add the output lines.

## Limits

- Nine text rules for common faults. They miss anything they do not name, and can be wrong about code written in unusual ways.
- It does not open a place file or see the object tree, so it cannot check that a named object exists.
- Not a substitute for running the game and reproducing the fault.

## Run it

    pip install -e ".[dev]"
    pytest
    uvicorn bugdesk.main:app --port 8080
