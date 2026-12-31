# Payer AI roadmap desk

Live: https://payer-ai-roadmap-desk.demo.tanglement.ai

Which health plan AI ideas go first, and what has to be true before one reaches production?

- Ten workshop ideas across utilization management, claims, care management, member services and administration, with editable figures
- A roadmap in quarterly waves, ranked by yearly value per build point, within a capacity you set
- Entry rules: work that touches coverage decisions or rests on weak data cannot enter the first wave
- Controls set for each idea by what it does (clinician decides, AI disclosed, cite or drop, approve each action, protected health information)
- A one-page client readout
- A go, hold or stop verdict from pilot counts

Python, FastAPI, plain JavaScript. No language model; the rules are plain code and are examples, not legal or clinical advice. All data is made up. Nothing is stored.

    ./run.sh setup && ./run.sh test && ./run.sh serve
