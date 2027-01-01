# Which AI product pictures and texts may go on the shop page?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://product-fact-content-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
![Claude readings, recorded](https://img.shields.io/badge/Claude-recorded_readings-D97757)

AI can make many pictures and texts for one sofa, and some show a sofa the shop does not sell.
This page checks twelve pieces against the product sheet, says which can be published, and what is wrong with the rest.

**Live demo: [product-fact-content-check.demo.tanglement.ai](https://product-fact-content-check.demo.tanglement.ai)**

The sofa, its maker, its facts and all figures are made up.

![Held pictures and texts, each with its fault in one sentence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/product-fact-content-check/docs/screenshot.png)

## Try it

1. Press **Check against the product sheet**. You read "7 can go on the shop page, 5 are held", the held ones on top.
2. Press **Approve these 7**. Nothing counts as released before this.
3. Under **Did the product change? Pick the new fact.** choose **Legs change to black metal**, then check again. You read "Before: 7 could go out. Now: 3. Five approved pieces must come down, one held piece is right now."
4. Open **Make it again** under a held picture. The recipe now says black metal. Press **Copy recipe**.

**Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Product sheet | Size, seats, legs, fabric, color swatch, care and origin, with three prepared versions |
| Picture check | Color of fabric and legs, seat cushions, legs in view, length in a straight front view, file label, right to each reference picture |
| Text check | Width in inches, feet or centimetres, seats, materials, stain, care, origin, environment and safety words |
| Approval | Tied to the piece and the facts it shows, lost only when one of those changes |
| Recipes | Four prompts, filled from the sheet, with the line that answers the fault marked. The page makes no pictures |
| Error table | Wrong pieces let through, right pieces held, and pieces sent to a person |

## How the AI is kept honest

- **The model only points.** A recorded reading says where the wall, fabric and legs are, and what a sentence claims. Code measures pixels and compares facts.
- **Light is not color.** A warm lamp makes oat look tan. Code divides the sofa's color by the color of the white wall, then compares with CIEDE2000, a color difference formula, with lightness counted half.
- **No guess without a wall.** With no wall, or two lamps of different color, the picture goes to a person.
- **No word passes unread.** A number, material, care, origin or environment word that no reading covers sends the text to a person.
- **The errors are shown.** On 12 pictures no limit was set on, with today's sheet, the check let no wrong one through, held 1 right one (legs in deep shade) and sent 1 to a person. Comparing the plain file color let none through, held 2 right ones, and passed the 1 that only a person can judge. On 12 texts the check made no error.

![A held picture with its ring, the color found and the color on the sheet](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/product-fact-content-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI app.py]
  A --> R[release.py: approvals and error counts]
  R --> P[pictures.py: wall, color, label]
  R --> C[checks.py: one check per fact]
  P --> D[(Pictures and recorded readings)]
  T[tools/render.py and record_readings.py] -. made once .-> D
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Measuring | Pillow, NumPy, own CIEDE2000 in `color.py` |
| AI | Recorded answers of a Claude model; no call while you use the page |
| Pictures | Own 3D renders made with Blender (`tools/render.py`) |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/product-fact-content-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m factcheck
```

Then open http://localhost:8080.

## Who runs it this way

All opened on January 1, 2027.

- [Product picture rules, Google Merchant Center](https://support.google.com/merchants/answer/6324350?hl=en): the photo reflects the exact color, pattern, finish and material, and a picture made with generative AI keeps its IPTC source type.
- [AI-made product data, Google Merchant Center](https://support.google.com/merchants/answer/14743464?hl=en): AI-made titles and descriptions are marked as such.
- [Brand guidelines, Adobe GenStudio](https://experienceleague.adobe.com/en/docs/genstudio-for-performance-marketing/user-guide/guidelines/overview): a brand record that each piece of generated content is checked against.
- [Vision guide for Claude models](https://platform.claude.com/docs/en/build-with-claude/vision): places in a picture are approximate, counts may be off, and the model cannot tell whether a picture is AI-made. So code checks the boxes and reads the label from the file.
- [CIEDE2000 test data of the formula's authors](https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/): the 34 pairs in the tests equal theirs.
- [IPTC digital source types](https://cv.iptc.org/newscodes/digitalsourcetype/): the two label values used here.
- US rules read for the text check: [16 CFR 323.2, made in the United States](https://www.law.cornell.edu/cfr/text/16/323.2), [260.4, environment claims](https://www.law.cornell.edu/cfr/text/16/260.4), [260.10, non-toxic claims](https://www.law.cornell.edu/cfr/text/16/260.10).

None of them checks or endorses this page. A held claim needs proof or a person; this is not legal advice.

## Technical details

- **Pictures:** our own 3D renders standing in for an image model's output, with faults put in on purpose. Their files carry the IPTC source type `algorithmicMedia`; a file from an image model must say `trainedAlgorithmicMedia`.
- **Texts:** recorded answers of a Claude model; the wrong ones were changed by hand.
- **Data:** 48 pieces, each judged one by one against three sheets. 24 set the limits, 24 give the numbers. The page shows 12 of the second 24.
- **Privacy:** a random cookie and your choices, in memory, for at most 500 visitors. No upload, no account.
- **Limits:** one sofa, one render script and plain walls, so the error counts say little about real model output. A side or angled view cannot prove the size.
- **Tests:** color pairs, tan pictures, approvals, uncovered words, a cut label, the unopened answer key.
- **Assumption:** every scene has a neutral white wall.
- **Left out:** picture making, uploads, video and posting to a shop.
- **Choice:** measure pixels in code. Not taken: asking a model whether the picture is right.
- **At ten times the size:** measure each file once when it is made and store the results, then recheck only pieces that show a changed fact.
- **People's data:** none is held.
