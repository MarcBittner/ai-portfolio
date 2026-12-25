# Claims in the README of network-idea-prototype-bench

- "The model writes a query, not code." | src/protobench/spec.py:36 | read spec.py and draft.py; the live draft was a typed query
- "The draft cannot touch the checks." | web/src/App.tsx:44 | walked on the live address with a headless browser, 2026-12-24: the four sample checks stayed after each draft
- "A red check stops publishing." | src/protobench/api.py:85 | walked on the live address with a headless browser, 2026-12-24: Publish was disabled at 100 hours; read the server branch
- "The author is named." | src/protobench/draft.py:66 | walked on the live address with a headless browser, 2026-12-24: "Drafted by qwen2.5-3b-instruct"
- "Network facts are computed." | src/protobench/engine.py:19 | walked on the live address with a headless browser, 2026-12-24: conduit sample listed CKT-201, CKT-203, CKT-205

## Not run

- The Run it block was run on a copy with Node 20, not 22, and with the virtualenv made by uv because this machine lacks the venv module.

## Pictures

pending: a script adds docs/main.webp and docs/after.webp later

## Unsure

none
