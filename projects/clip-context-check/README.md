# Does a short clip still say what was said?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clip-context-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Claude](https://img.shields.io/badge/Claude-recorded_answers-D97757)

Every word in a founder's clip can be real and the clip still false, because the sentence that changes it was cut off or comes minutes later. This checks a clip against the rest of the talk.

**Live demo: [clip-context-check.demo.tanglement.ai](https://clip-context-check.demo.tanglement.ai)**

The founder, the host, the talks, the buildings and all sums are made up.

![Six clips checked, with what each held clip leaves out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clip-context-check/docs/screenshot.png)

## Try it

1. Press **Check the six clips**. Three can go to a person for approval and three are held.
2. On clip 3, "We own three hundred apartments", press **Open clip**. Two later corrections are marked MISSING.
3. Tap the sentence at 7:33 and press **End here**. The card reads "Before: 3 seconds, held. Now: 36 seconds, fair."
4. On clip 5, press **Open clip**, then **Shortest fair cut**. The correction comes minutes later, so you get two choices: two pieces with a visible jump, or leave the moment out.

## What it does

| Part | What it does |
|---|---|
| Six cards | What the viewer hears, beside what was also said, word for word, with the time |
| Move the cut | Any stretch of whole sentences, checked at once |
| Play | Captions word by word in a phone frame; captions only, no sound |
| Captions | Five platforms; numbers and quoted phrases must be in the current cut |
| Why this clip | Inquiries by how a past post opened, from 60 made-up posts |
| Downloads | WebVTT with a time for each word, and a cut list; a held clip gets HTTP 409 |

Automation tools can ask before a publish step:

```bash
curl -s https://clip-context-check.demo.tanglement.ai/api/check \
  -H 'content-type: application/json' -d '{"talk":"long","start":17,"end":17}'
```

It answers `fair`, `held` or `person`, with the missing sentences and the shortest fair cut.

## How the AI is kept honest

- **A model reads each talk once.** It writes links: this sentence is changed by that one, in one of six ways, with the words that do it. Prompts, answers, picks and captions are in the repository.
- **Code refuses unproven words.** A link is dropped unless its words stand letter by letter in the named sentence.
- **Code decides, not the model.** Every sentence that changes one inside the cut must be inside too, followed link to link. A test compares this with a second method on every stretch of up to 40 sentences.
- **A promise of returns never passes alone.** Word patterns hold it for a named, made-up approver.
- **The mistakes are shown.** 72 cuts were labelled before the links existed. The tool lets 2 of 36 unfair ones through and holds 6 of 36 fair ones for nothing. A list of 51 risky words lets 21 through and holds 10.

"Fair" means only that nothing found in the talk changes the cut. The picking prompt asks for bold one-sentence openers, such as a flat statement of a perfect record, so that the check has something to hold; the prompt is in the repository.

![A moved cut that turned from held to fair](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clip-context-check/docs/detail.png)

## Who runs it this way

- [Mux podcast clipping guide](https://www.mux.com/docs/prompts/podcast-clips): timed transcript in, candidates of 30 to 60 seconds out, and a person chooses.
- [17 CFR 240.10b-5](https://www.law.cornell.edu/cfr/text/17/240.10b-5) and [275.206(4)-1](https://www.law.cornell.edu/cfr/text/17/275.206(4)-1): leaving out a fact can mislead; benefits need fair treatment beside risks.
- [FINRA Rule 2210](https://www.finra.org/rules-guidance/rulebooks/finra-rules/2210): no promissory claims, and a principal approves.
- [X character counting](https://docs.x.com/fundamentals/counting-characters) and [YouTube Shorts length](https://support.google.com/youtube/answer/15424877): the two limits checked.
- [Demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents): test both sides.
- [WebVTT](https://www.w3.org/TR/webvtt1/): the captions format.

None of these pages was opened from the build machine; all but WebVTT were read as search excerpts. The app follows their idea, claims no compliance and gives no legal advice.

## Architecture

```mermaid
flowchart LR
  T[Talk with word times] --> M[Claude, once, recorded]
  M --> V[store.py: refuse unproven links]
  V --> D[decide.py: any cut]
  B[Browser page] --> A[api.py: FastAPI]
  A --> D
  A --> C[captions.py, posts.py, count.py]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with inline script |
| Data | JSON files; SQLite in memory for past posts |
| Model | Recorded Claude answers; no model call at run time |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/clip-context-check
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
uvicorn clipcheck.api:app --port 8080
```

## Technical details

- **Privacy:** no sign-in, cookies or uploads; the server keeps nothing a visitor does.
- **Limits:** 2 KB a request, 240 calls a minute per address. Links the model missed are missed. Promise patterns can be worded around.
- **Data:** three made-up talks, rebuilt by `tools/`.
- **Tests:** traps, refused links, shortest cut, refusals, the count.
- **Assumptions:** a clip is whole sentences from one talk, and the whole talk is available.
- **Left out:** video, sound, posting, accounts, uploads, view scores.
- **Main choice:** links once, decisions in code. Not taken: asking a model about each cut, which is slower and can differ between two presses.
- **At ten times the size:** long talks would be read in overlapping parts, with links across parts checked separately, and results stored.
- **People's data:** none is held.
- **Legal duties:** real use needs the speaker's consent and a reviewer who knows the rules for the firm's offers.
