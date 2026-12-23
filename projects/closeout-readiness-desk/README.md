# closeout-readiness-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://closeout-readiness-desk-demo.tanglement.dev

![project portfolio with one blocked project and what is holding its invoice](docs/screenshot.png)

A supplier of electrical distribution equipment cannot bill a field service project until the inspection is signed, the test and commissioning records are on file and the order agrees with the purchase order. The person who administers those projects needs to know which can be billed today and who to chase for the rest. This desk shows that for each project and will not release one that is missing something. All customers, people and figures are invented.

## Try it

1. Press **Reset sample data**. **P-24107** is selected: an inspection item is open and the report is not signed off, so **Release to invoicing** is off.
2. Press **Close item**, then **Record sign-off**, then **Release to invoicing**. The project shows **Invoiced** and the totals at the top move. **Record payment and close** finishes it.
3. Select **P-24118** and press **Record approval** on its change order. A new line appears because the order total no longer matches. Press **Correct order total**, then **Attach corrected report** for the wrong serial number. The project is now **Ready to invoice**.
4. Select **P-24121**, press **Use sample notes**, then **Log call and pull actions**. New actions appear under **Commissioning**, and the retorque work holds the invoice. The first run can take half a minute.
5. Press **Draft chase note** for a message grouped by who owes what. **Download status report** gives the whole portfolio as a spreadsheet file.

## Why it is built this way

- Readiness is worked out from the records each time. There is no field where someone can type "ready".
- The server refuses an early release or close. The greyed button is only a convenience.
- A language model reads call notes, but it may only pick sentences that are really in them. The action is the note's own words. If the model is down, keyword rules do the job and the screen says so.
- The chase note is built by code from the open items, so it cannot leave one out or invent one. Nothing is sent.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), one HTML page with plain JavaScript.
- Readiness rules are in `src/closeout/rules.py`; call note reading is in `src/closeout/notes.py`.
- State is in memory and shared by visitors. A restart or **Reset sample data** restores it.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the keyword rules are used.
- Tests (pytest) cover each blocker, refused releases, the CSV report and the checks on model output.
- Not included: sign-in, file uploads ("Attach document" only marks it on file), connections to an inspection or accounting system.

```sh
docker build -t closeout-readiness-desk . && docker run -p 8080:8080 closeout-readiness-desk
```
