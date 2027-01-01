# Will the pipes and ducts fit above the ceiling?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ceiling-space-run-router.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-12-512BD4?logo=csharp&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![Tesseract](https://img.shields.io/badge/OCR-Tesseract-5A5A5A)](https://github.com/tesseract-ocr/tesseract)

A trade contractor has to get air ducts, drain pipes and wire tubes through the space above a ceiling, between the steel. This app finds a route for each one, or says why one cannot fit and what change would let it.

**Live demo: [ceiling-space-run-router.demo.tanglement.ai](https://ceiling-space-run-router.demo.tanglement.ai)**

The floor, the drawing and every size are made up.

![The answer, the controls and the routes drawn in 3D](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ceiling-space-run-router/docs/screenshot.png)

## Try it

1. Open the page. It reads **11 of 12 runs fit.** Drain pipe D-3 does not: beam B-3 leaves 2 in under it and the pipe needs 3 in.
2. Set **Room above ceiling** to **28 in** and press **Route again**. It reads **12 of 12 runs fit.** Under **What changed**: D-3 now fits.
3. Press **Reset sample data**. With **Beam (steel)** on **B-3**, set **Move beam** to **48 in east** and press **Route again**. All 12 fit.
4. Press **Reset sample data**. Set **Drawing picture** to **Smudged scan** and press **Route again**. Sizes the reader is unsure of wait beside their cut-out of the drawing. Pick **16 in** for S-3 width and press **Use this size**.

## What it does

| Part | What it does |
|---|---|
| Verdict | How many runs fit, why one does not, and changes that were tried and work |
| Controls | Ceiling space, move a beam, drawing version A or B, clean or smudged picture |
| Views | 3D, plan from above and section from the side, drawn on canvas |
| Every run | Size and route length, and how many runs the plain way would fit |
| Drawing | The schedule as read by Tesseract, with unsure sizes left for a person |

## Why it is built this way

- **A separate program judges every layout.** `src/Check` references nothing of the route finder. It tests overlap with full size, cut steel, joined ends and falling drains. A test runs it on 1,000 random floors.
- **"Cannot fit" is proven or not claimed.** Proofs use a flood fill between the faces of the steel, the fall a drain needs, or an opening too small for the runs that must cross it. Otherwise the page says "not found".
- **Priority-based search over A\*.** Each run is planned alone. Where two collide, both orders are tried, and the later run goes around the earlier. Every layout returned is free of collisions. The search is neither complete nor optimal. It starts from the plain result, so it never fits fewer runs.
- **Drains are their own search.** A drain pipe falls at its slope with each step, may drop further and never climbs.
- **A doubtful size is not used.** Two readings must agree, each with confidence of 70 or more, and the size must be in the catalog.

![A smudged scan with the doubtful sizes left to a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ceiling-space-run-router/docs/detail.png)

## Measured

From [measurements.json](src/Web/wwwroot/measurements.json), taken on one 4-core build machine.

| 1,000 random floors, 12 runs each | One after another | This search |
|---|---|---|
| Floors with all 12 routed | 59 | 631 |
| Runs routed, of 12,000 | 8,935 | 11,158 |
| Median time per floor | 0.13 s | 1.19 s |
| 95th percentile | 0.55 s | 4.0 s |

Of the 369 floors the search did not finish fully, 48 have a proof and 264 hit the search limit. The checker found no fault.

Reading 100 made-up test drawings: clean ones gave 800 of 800 sizes right. Smudged ones gave 683 of 800 right, left 116 to a person and **accepted 1 wrong size**. Peak memory on the sample floor was 110 MB in a container held to 256 MB and half a processor.

## Who runs it this way

Opened on 2027-01-01.

- [Multi-agent pathfinding](https://en.wikipedia.org/wiki/Multi-agent_pathfinding): prioritized planning is sound but neither optimal nor complete.
- [Conflict-based search](https://ojs.aaai.org/index.php/AAAI/article/view/8140): the two-level optimal method this design was weighed against.
- [Priority-based search](https://arxiv.org/pdf/1812.06356): the method used here.
- [Plumbing slope table](https://www.iccsafe.org/wp-content/uploads/2018_ipc_ess_p61.pdf): 1/4 in per foot up to 2.5 in pipe, 1/8 in from 3 to 6 in.
- [Tesseract](https://github.com/tesseract-ocr/tesseract) and its page on [preparing images](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html): the reader.

## Architecture

```mermaid
flowchart LR
  B[Page and canvas] --> W[ASP.NET Core]
  W --> O[ScheduleReader] --> T[Tesseract]
  W --> R[Router: A*, priority search, proofs]
  W --> C[Check: separate judge]
```

## Stack

| Layer | Choice |
|---|---|
| Server and search | C#, .NET 8, ASP.NET Core |
| Reading | Tesseract, with image preparation in C# |
| Page | HTML, CSS, JavaScript, canvas |
| Drawings | Python and Pillow script, output committed |
| Tests | xUnit |
| Container | Docker on `python:3.11-slim-bookworm` |

## Run it

Needs the .NET 8 SDK and Tesseract 5 with English data.

```bash
cd projects/ceiling-space-run-router
dotnet test tests/Router.Tests
dotnet run --project src/Web -c Release
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no cookies, nothing a visitor sends is stored. Finished answers are kept in memory by their choices only.
- **Limits:** one search at a time, 4 seconds per search plus time to try ways out, request body up to 4 KB.
- **Data:** made up. Tests cover the checker, proofs, failure and recovery, reading and the API. Reading tests are skipped where Tesseract is missing.
- **Assumptions:** right-angle routes on a 6 in plan grid and 1 in height steps. A run is as wide in both plan directions. Sizes include insulation, and touching is allowed. A drain ties into a stack at any lower height.
- **Left out:** own drawings, CAD and BIM files, hangers, access clearances and fittings.
- **Main choice:** priority-based search, not conflict-based search. The latter is optimal but must split on overlapping volumes, and gets slow when runs are tight.
- **Ten times larger:** split the floor at beams, route coarse before fine, and search in parallel workers.
- **Data location and legal duties:** no personal data is held. Any real floor would need the locally adopted building codes checked.
