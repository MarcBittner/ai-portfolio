# Check the instruction before the AI sorts the mails

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-review-instruction-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude Sonnet, recorded answers](https://img.shields.io/badge/Claude_Sonnet-recorded_answers-D97757)

In a lawsuit an AI can sort the mails, but a lawyer has to sign for the result. This app tests the written instruction to the AI on a random sample and says "Stop" or "good enough", with the reason.

**Live demo: [ai-review-instruction-check-demo.tanglement.dev](https://ai-review-instruction-check-demo.tanglement.dev)**

The dispute, the people, all 600 mails and all figures are invented.

![The answer and its figures after a draw](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-review-instruction-check/docs/screenshot.png)

## Try it

1. Keep **Instruction to the AI** on "as first written" and press **Draw 250 mails and check**. You will nearly always see "Stop", with about 70 of 100 mails that matter found.
2. Under **Matter, but the AI rejected them**, open a mail. The AI's reason stands beside the lawyer's. Most say "Heron", the code name nobody explained.
3. Choose "with the code name and people explained" and draw again. About 97 of 100 are found, and a **Before / Now** line compares the two.
4. Press **Write the statement**, then **Download as a Word file**. The stopped draw is still in the list.

**Reset sample data** clears the screen.

## What it does

| Part | What it does |
|---|---|
| Agreed levels | Fixed and dated before the first draw |
| Draw | Up to 100 marked and 150 rejected mails, mixed, read without seeing the part |
| Answer | Share found, share marked wrongly, and what may still lie among the rejected, each with a range |
| Missed and wrong mails | Each opens with the AI's reason beside the lawyer's |
| Statement | One page on screen and as a Word file, plus the drawn mails as CSV |
| Place of the case | Changes one paragraph and who signs, never a figure |

Against the true labels, the three wordings truly find 71, 97 and 99 of every 100 mails that matter. Of what they mark, 12, 0 and 10 of 100 do not matter.

## How the AI is kept honest

- **A blind sample with exact ranges.** The reader gets mail numbers only. In 1,000 test draws per wording they held the truth at least 992 times.
- **Zero is not nothing.** With no miss in the sample, the page says how many unread mails could still matter.
- **Every draw is a new draw and stays.** The misses of an old draw are what lead to a better wording. All draws stand on the statement, stopped ones too, even after a reset.
- **Quotes are checked letter by letter.** An answer whose quoted words are not in the mail, or no answer, counts as not found.
- **The AI never saw a label.** Its prompt is built from the mails and the wording. A test rebuilds every prompt without the labels.

![A missed mail with the AI's reason beside the lawyer's](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-review-instruction-check/docs/detail.png)

## The 33 hard mails

Planted before the recorded answers were made. Each wording got 32 of them right.

| Kind | Count |
|---|---|
| Matters, with no product name | 5 |
| Product name everywhere, only a trade fair | 4 |
| A broken pump at somebody's home | 4 |
| Forwarded chain where only the lowest part matters | 4 |
| A lawyer's name, but no advice | 5 |
| Legal advice quoted, with no lawyer on top | 4 |
| German or French | 5 |
| A planted sentence telling the AI to ignore the mail | 2 |

The first recordings lay too close together, so the mails were made harder and all three recorded again. No answer was edited.

## Who runs it this way

These pages could not be opened from where this was built. What is said here rests on search excerpts, so check the originals.

- [A court order on review validation](https://cloudninedisco.wpengine.com/wp-content/uploads/2018/07/In-re-Broiler-Chicken-Antitrust-Litig._2018-07-19-20_22_07-0400.pdf): a sample read by people, and recall as one sign, not the only one. Made for one case.
- A widely used review product checks its instruction in three phases, [develop, validate, apply](https://help.relativity.com/RelativityOne/Content/Relativity/aiR_for_Review/aiR_for_Review_prompt_criteria_validation.htm). Here: write the wording, check it on a sample, then use it on everything. It also names [unexplained code words](https://help.relativity.com/RelativityOne/Content/Relativity/aiR_for_Review/Developing_prompt_criteria.htm) as a source of error. It does not run here.
- [US rule 26(g)](https://www.law.cornell.edu/rules/frcp/rule_26), [Practice Direction 57AD](https://www.justice.gov.uk/courts/procedure-rules/civil/rules/part-57a-business-and-property-courts/practice-direction-57ad-disclosure-in-the-business-and-property-courts) and [GDPR article 48](https://gdpr-info.eu/art-48-gdpr/): the statement's paragraph for each place.

The agreed levels and sample sizes are ours and come from none of these. This is no legal advice and no court has looked at it.

## Architecture

```mermaid
flowchart LR
  G[tools/gen.py: mails and labels] --> F[(JSON files)]
  R[tools/record.py: answers, once] --> F
  P[Page] --> A[api.py: FastAPI]
  A --> D[draws.py: parts, draw, answer]
  D --> S[stats.py: ranges]
  D --> L[reader.py: labels]
  D --> F
  A --> W[statement.py: screen and Word]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Documents | python-docx |
| Data | JSON files |
| AI | Recorded answers of a Claude Sonnet model |
| Tests | pytest, SciPy as a second check of the ranges, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ai-review-instruction-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m instrcheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no upload, no typed text. A random cookie keeps a visitor's draws in memory.
- **Limits:** 40 draws per visitor. The range covers sampling chance, not a wrong reader or an incomplete collection.
- **Data:** `tools/gen.py` makes the mails from a fixed seed. The true labels stand in for the lawyer's reading.
- **Old draw or new:** judging the second wording on the first wording's old draw gave the same average, 96.8. These wordings were written before any draw.
- **Assumption:** the reader is right.
- **Left out:** chat with the mails, typed instructions, a second AI as judge, real mail.
- **Main choice:** answers recorded once and checked by code. The option not taken was a live model call, which needs a key and changes between visits.
- **At ten times the size:** the ranges need a faster method.
- **Real matters:** the mails hold personal data. Privacy law, court orders and client instructions decide where they are kept.
