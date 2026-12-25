# Clinical Note Coding Evals

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinical-note-coding-evals.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A dental office turns each visit note into billing codes. A wrong code bills work that was not
done. This app scores a change to the coding instructions, code by code,
before the change is allowed into use.

**Live demo: [clinical-note-coding-evals.demo.tanglement.ai](https://clinical-note-coding-evals.demo.tanglement.ai)**

All notes, labels and fees are invented.

![Scores for one prompt version, by slice and by code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-note-coding-evals/docs/main.webp)

## Try it

1. Press **Reset demo**, then **Run eval on production**. Version v2 is scored on the notes: 93.3% of expected fees are captured, and $8760 is billed without support.
2. Press **Open a failed case**. A crown was only recommended, but v2 coded it. The expert labels, the coded result and the judge's reason appear together.
3. Press **Show failure clusters**, then **Add as test case** on one. The first press for a cluster adds a labelled note to later runs.
4. Press **Try to promote v4**. The gate blocks it and names the diagnostic and preventive-perio slices. Press **Promote v3**. It passes and becomes production.
5. Press **Ask a live model about the case**. When a model answers, the page shows its label, the start of its raw reply and the codes compared with the experts.

The demo has one shared state, so another visitor may have changed the production version. **Reset demo** puts it back to v2; press it if v3 is already production before step 4.

## What it does

| Part | What it does |
|---|---|
| Eval | Scores a prompt version by slice and by code, with fees captured and fees billed without support |
| Cases | Shows each note beside the expert labels and the evidence judge |
| Failure clusters | Groups errors that match a known cause and suggests a prompt fix |
| Gate | Compares a candidate with production. **Promote if it passes** makes it production |

## How the AI is kept honest

- **The scores do not come from a model.** Each prompt version has a rule-based stand-in, so a run repeats exactly. The limit: the stand-ins do not follow the prompt text word for word, and the gate tests the stand-ins.
- **A change is judged per code, not on one blended score.** On the built-in notes, v4 moves overall F1 by less than half a point and is still blocked, because bitewing precision and cleaning recall fall. The limit: a per-code drop under 2 points passes that check, and codes with fewer than 3 labelled examples are not checked one by one.
- **Code checks the live model's reply.** Codes that break a billing rule are held. The limit: this does not check that the sentence supports the code.
- **The evidence judge is measured too.** It agrees with hand labels on 92.7% of 41 sentences. Below 90% agreement or a kappa of 0.7, the gate fails. The limit: it cannot see a right procedure with the wrong tooth or surface count.

![The gate blocking v4 and naming the failing checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-note-coding-evals/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> R[Rule stand-ins for v1 to v4]
  R --> S[Scores and judge] --> G[Gate]
  A --> D[(SQLite: production, runs, added cases)]
  A -->|live question only| M[Model gateway]
  M --> V[Reply checks] --> S
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file, no build step |
| State | SQLite, in `DATA_DIR` or the system temp folder |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11+.

```bash
cd projects/clinical-note-coding-evals
./run.sh setup
./run.sh test
./run.sh eval gate v4   # exits 1: blocked
./run.sh serve          # http://127.0.0.1:8043
```

Without `LLM_GATEWAY_URL`, the live button shows the rule result and says no model answered.

## Technical details

- **Data:** 21 scenario templates generate 78 notes, each labelled with codes and the supporting sentence. They include declined and planned work. The catalog has 17 codes.
- **Gate checks:** judge agreement, per-code precision and recall, F1 per slice, a floor of 0.70 per slice, and billed-without-support fees not rising. Cases added in the demo count in the page's gate. The command line leaves them out.
- **Command line:** `python -m codingevals.cli gate v4` compares with v2, not with the version promoted in the page.
- **Privacy:** a live question sends the prompt, the code list and the invented note to the gateway, with an address taken from the request as a header.
- **Limits:** each code is kept once per note, and the billing rules apply to the whole note, not per tooth. So two teeth with different composite codes are both held. The live request fails on a complete reply that lists codes as objects instead of pairs, and on a reply with an empty list of choices or null text.
- **Not a benchmark:** the notes come from templates written alongside the rules. The numbers guard the pipeline and say little about a real model.
- **Not included:** sign-in and state per visitor.
