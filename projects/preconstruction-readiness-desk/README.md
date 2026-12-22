# preconstruction-readiness-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://preconstruction-readiness-desk-demo.tanglement.dev

![readiness desk screen](docs/screenshot.png)

A preconstruction engineering lead has to know that a fiber or data center design package is complete and buildable before it is priced and handed to the field. This desk checks each package against written standards, blocks release until every failed check is closed, and shows who has the hours to close them. All data is invented. The first load can take about a minute if the app has been idle.

## Try it

1. Press **Reset sample data**. **Open findings** reads 9, PKG-101 is **Blocked · 7** and **Release to estimating and field** is greyed out. In the workload table D. Rios is over capacity.
2. In the PKG-101 review, press **Draft RFI** under *BOM revision matches drawing revision*. A request for information appears, with who wrote it (a model or the house template) and what was checked.
3. Press the other button on each of the seven findings, such as **Reissue BOM at rev D**. Then press **Release to estimating and field**. **Released** reads 1 of 4 and the lessons log lists seven entries.
4. Set the **Engineer** for PKG-102 to **N. Okafor**. D. Rios drops to 14 h of 32 h.
5. Press **Export review to Excel** to get a workbook with a Findings sheet and a Workload sheet.

## Why it is built this way

- Checks are plain calculations (slack, conduit fill, optical loss, revision match), so every block shows its numbers and the same package always gets the same answer.
- The server refuses to release a package with an open finding. The greyed out button is only a convenience.
- A language model may word an RFI, and code checks it: package named, a question asked, no number that is not in the finding. Otherwise the house template is used and the screen says so.
- Every closed finding is logged against the standard it broke, so repeat causes can be fed back into the standards.

## Technical details

- Python 3.11 and FastAPI (REST API, `/docs`), one static page with plain JavaScript, openpyxl for the Excel export.
- Data is held in memory, shared by all visitors and reset on restart.
- Standards: 10% cable slack, 40% conduit fill, and TIA-568 maximum loss values for single-mode links (0.5 dB/km, 0.3 dB per splice, 0.75 dB per connector pair).
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Tests (pytest) cover the fill and loss math, release blocking, reassignment, the Excel export and the RFI checks.
- Not included: sign-in, drawing file import, BIM model checks, a database.

```sh
docker build -t preconstruction-readiness-desk . && docker run -p 8080:8080 preconstruction-readiness-desk
```
