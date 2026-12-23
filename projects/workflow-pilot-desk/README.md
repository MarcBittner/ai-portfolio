# workflow-pilot-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://workflow-pilot-desk-demo.tanglement.dev

![three workflows with their test results and the call on each](docs/screenshot.png)

An operating company has several slow office jobs and wants to know which ones AI should take over. This desk tries each candidate on past work the staff already did, says ship, rework or not worth it, and after rollout shows whether people really use it. The company is a heating and cooling business, and all data is invented.

## Try it

1. Read the three cards under **First prototype**. Enquiry routing and invoice lines say **Rework** because of harmful cases. Supplier credit memos say **Not worth automating**.
2. On the invoice card press **Test against past work**. Harmful rows come first: the prototype bills for parts the technician did not replace.
3. In **Prototype**, choose **Rebuilt around how the team works**. Both Rework cards change to **Ship**.
4. Press **See six weeks of rollout**. One crew is slower to take it up, and the line for the board shows the measured yearly figure below the plan.
5. Press **Test against past work** on the enquiry card, then **See six weeks of rollout**. The after-hours team is throwing drafts away.

## Why it is built this way

- A prototype is judged on past work with a known answer, so the call does not rest on how good a demo looked.
- One harmful case blocks shipping, whatever the average says. Booking a no-heat call for later is not the same kind of error as a missed filter.
- Unsure answers go to a person. Moving the slider shows what that costs in saved time.
- The board figure is recalculated from drafts people actually used, and rollout stays closed until the test passes.

## Technical details

- Python 3.11 and FastAPI (`/docs`), with one static HTML page. No database: every figure is recalculated from the cases in `src/pilotdesk/cases.py`.
- The two built-in prototypes are keyword and clause rules, not a language model, so results repeat exactly. With `LLM_GATEWAY_URL` set to an OpenAI-compatible endpoint, a **Language model** choice appears and is tested the same way. A reply outside the allowed answers goes to a person.
- The second prototype was written with these past cases in view, so its score shows the method, not how it would do on new work.
- Yearly net is minutes saved at $38 an hour, less $150 a month of upkeep. Ship needs no harmful case, 90% agreement and $5,000 a year.
- Tests (pytest, run in CI) cover the call on every workflow, work-not-done billing, the rollout gate and the model reply check.
- Not included: sign-in, saved edits, a connection to a job or billing system.

```sh
docker build -t workflow-pilot-desk . && docker run -p 8080:8080 workflow-pilot-desk
```
