# design-control-review-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://design-control-review-desk-demo.tanglement.dev

![release review screen with open findings](docs/screenshot.png)

Before a medical software release is approved, someone in quality has to show that every requirement is designed and tested on the release build, that risks are controlled, that third-party code and internal tools are accounted for and that security issues are closed. This desk does that pass, lists what blocks the release and builds the evidence packet. All records, products and people are invented, and it is not a regulatory determination.

## Try it

1. **Variant calling pipeline 3.2** is loaded and reads **Not ready for release**, with each finding tied to a clause.
2. Press **Record fix** on the VT-12 finding (a test run on an older build). The finding closes, the count drops and the traceability matrix updates.
3. Press **Draft note to the team** for a short plain summary, labelled with where it came from.
4. Press **Build audit evidence packet** for the traceability table, open findings and third-party software list.
5. Open **Clinician report portal 2.1** (one usability finding) and **Variant classifier patch 1.4.1** (ready for quality approval).

## Why it is built this way

- Rules decide and each finding names the clause it rests on. A model only words the note.
- A model draft is shown only if it names no record and states no number that the findings lack, and does not call a blocked release ready.
- It works with no model at all, and the tests never call one.
- Recording a fix replays it on a copy of the records, so visitors cannot spoil the demo for each other.

## Technical details

- Python 3.11, FastAPI and one static page. `src/dcreview/rules.py` holds the checks, `data.py` the invented records, `narrate.py` the optional model call (`LLM_GATEWAY_URL`).
- Checks cover parts of IEC 62304, ISO 14971, ISO 13485, IEC 62366-1 and the FDA premarket cybersecurity guidance. The code review independence rule is a site procedure, not a clause of a standard.
- Tests cover that the planted defects are found and nothing else, that fixes close only their own finding, and that an overreaching model draft is rejected.
- Not included: the full standards, stored records, sign-in or electronic signatures.

```sh
docker build -t design-control-review-desk . && docker run -p 8080:8080 design-control-review-desk
```
