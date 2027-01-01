# Which AI attack defenses to build first

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-attack-defense-picker-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A director has 24 engineer-weeks and eleven possible defenses against AI attacks. This app says which to build,
what that saves a year and what stays open.

**Live demo: [ai-attack-defense-picker-demo.tanglement.dev](https://ai-attack-defense-picker-demo.tanglement.dev)**

The firm, its threats, tools, test results and losses are all made up.

![The plan for the quarter with eight threats before and after](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-attack-defense-picker/docs/screenshot.png)

## Try it

1. Press **Choose what to build**. You read: build these five, expected loss falls from 6.5 to 2.3 million dollars a year, two threats stay open.
2. In **Somebody wants this built first**, choose **Cloned-voice detector (suggested)**. It takes 9 weeks and pushes out a change worth more. The loss left is now 2.8 million. The page says it would join the plan if call-backs are missed in more than 84 of 100 calls.
3. Press **The one page for the board**. The same figures, on one printable page.
4. Go back and press **A quarter where it is too close to call**. Two plans are 0.03 million apart, and the page names the test that would settle it best.

## Screens

| Screen | What it does |
|---|---|
| Main page | The answer, the build order, how sure it is, open threats, and eight threats with ranges |
| The one page for the board | What we build, what we do not, who carries the rest, three measures, how sure |

Fold-outs show the data lines behind each item and the count below. **Reset sample data** starts over.

## Why it is built this way

- **A defense is worth what it adds.** Each one stops an attack at one step. A later step only works on what got through. Two of the same kind at the same step count once, the better one. That is deliberately careful.
- **Every mix is tried.** Eleven items make 2048 mixes. The code works out all of them and takes the lowest loss that fits the weeks, including needed-first items.
- **An own test counts for more than a seller.** A test becomes a beta range from stopped and not stopped. A seller's 95 becomes anything from 0 to 95. That is a choice of this tool.
- **Hidden instructions are never solved.** At least 5 of 100 attempts always get through. Taking rights away shrinks the loss; a filter only lowers how often.
- **Close calls are said aloud.** Plans less than 0.1 million apart are called too close, with the test and number of tries that would most often separate them.

![The plan when the voice detector is put first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-attack-defense-picker/docs/detail.png)

Against the usual way (rank each item alone by loss removed per week), on 400 made-up quarters:

| Overlap | Ranking left more open | By, middle case | Ranking just as good |
|---|---|---|---|
| Much | 112 of 134 | 0.11 million | 22 of 134 |
| Some | 82 of 133 | 0.13 million | 51 of 133 |
| None | 48 of 133 | 0.07 million | 85 of 133 |

With no overlap the ranking is often as good.

## Who runs it this way

These public pages shaped the design. **None could be opened from the build machine.** What is said here was read in search extracts on 1 January 2027, so check each page before relying on it.

- [NIST IR 8596](https://csrc.nist.gov/pubs/ir/8596/iprd), an initial preliminary draft, groups the work into securing AI, defending with AI and thwarting AI-enabled attacks.
- [The UK cyber security centre](https://www.ncsc.gov.uk/blog-post/prompt-injection-is-not-sql-injection) writes that for hidden instructions one can only reduce likelihood or impact.
- [OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) advises least rights and a person for high-risk actions.
- [New York's financial regulator](https://www.dfs.ny.gov/industry-guidance/industry-letters/il20241016-cyber-risks-ai-and-strategies-combat-related-risks): guidance on AI cyber risk.
- [FinCEN](https://www.fincen.gov/system/files/shared/FinCEN-Alert-DeepFakes-Alert508FINAL.pdf) warns of faked identity documents made with AI.
- [A description of FAIR](https://www.techtarget.com/searchsecurity/tip/Using-the-FAIR-model-to-quantify-cyber-risk): how often times how much, in ranges, drawn many times. This app follows that idea only.

The loss figures are invented, not taken from these.

## Architecture

```mermaid
flowchart LR
  B[One web page] --> A[FastAPI]
  B --> P[board.py: board page]
  A --> R[report.py: sentences]
  P --> R
  R --> E[engine.py: every mix, 2000 draws]
  E --> Y[(plan.yaml, second.yaml)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with plain JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn |
| Arithmetic | NumPy |
| Data | YAML files in the repository |
| Tests and container | pytest, ruff, Docker |

## Run it

Needs Python 3.11.

```bash
cd projects/ai-attack-defense-picker
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m defpick
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no upload, nothing kept about a visitor. No language model takes part.
- **Limits:** one quarter, one forced item.
- **Data:** `src/defpick/data/plan.yaml`, with changes for the second quarter.
- **Tests:** each rule above, the board against the screen, and a second slow count.
- **Assumptions:** threats and figures are independent.
- **Left out:** budget slider, multi-quarter roadmap, live attack tests, maturity score.
- **Main choice:** try every mix rather than use a solver.
- **Ten times the size:** an integer optimizer would replace the listing of mixes.
- **Data location and duties:** no personal data is held.
- **Not claimed:** safety or legal compliance.
