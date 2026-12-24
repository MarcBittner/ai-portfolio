# rescan-proven-fix-queue

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://rescan-proven-fix-queue-demo.tanglement.dev

![main screen](docs/screenshot.png)

A security engineer has to get cloud problems fixed by a deadline, and later show an auditor that they were. A ticket marked "done" proves neither. This demo merges repeated scanner alerts into one finding, keeps its deadline, and closes it only when a fresh check of the cloud resource passes. All data is invented.

## Try it

1. The finding **Customer export bucket is readable by anyone** is already selected. It reads **Ticket done, not proven** and **2 d left**. Press **Check the fix: rescan**. You see **Rescan failed**: the bucket policy still allows anyone. The finding reads **Reopened: rescan failed** and the due date has not moved.
2. Press **Request risk acceptance** (the fields are filled in). It is refused: a critical finding on an internet-facing resource has to be fixed.
3. Press **Draft note to engineering**. You see a note naming the resource, severity and due date, and whether a model or the rule-based template wrote it.
4. Press **Deploy follow-up change (simulated) and rescan**. You see **Rescan passed** and **Closed within SLA**.
5. Press **Download audit evidence (CSV)**. The row for this finding shows `closed_by_rescan` yes, `within_sla` yes, `reopened` 1 and the full history.

**Reset sample data** puts everything back.

## Why it is built this way

- Only a rescan closes a finding. A ticket is a claim, and an audit needs proof.
- The clock starts when the first scanner saw the problem. Reopening or accepting it never restarts the clock, so a deadline cannot be reset by paperwork.
- Severity follows exposure: internet-facing with sensitive data goes up one level, an empty sandbox goes down one. The screen says which rule applied.
- A model may word the note, but code checks it. A wrong date, a missing resource name or a claim that the problem is fixed brings back the template. The account number is not sent to the model.

## Technical details

- Python 3.11 and FastAPI, with one static page in plain JavaScript.
- `rules.py` holds merging, severity, SLA dates, rescan and risk acceptance. `data.py` holds the sample alerts and resources. `ai.py` drafts and checks the note.
- State is in memory. Visitors share it. It starts again on restart, on reset and on a new day, because the sample dates are relative to today.
- Risk acceptance needs an approver outside the owning team, a written control and an end date of at most 90 days. An expired one returns the finding to its first clock.
- Tests: pytest covers the merge, the clock, the failed and passing rescan, the acceptance rules, the note checks, the fallback and the CSV export.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when it fails, the template is used.
- Not included: connections to real scanners or a cloud account (the resources and the rescan are simulated), sign-in, stored history.

```sh
docker build -t rescan-proven-fix-queue . && docker run -p 8080:8080 rescan-proven-fix-queue
```
