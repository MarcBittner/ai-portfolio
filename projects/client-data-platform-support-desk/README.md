# Data platform support desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://client-data-platform-support-desk-demo.tanglement.dev

![An incident with its cause, the proposed setting change and the store totals](docs/screenshot.png)

A team that runs data platforms for several clients gets a ticket when a report is wrong, with a deadline to fix it. This demo takes one ticket from complaint to close: find why last night's load failed, try the fix on a copy, apply it, tell the client in plain words, and record it in that client's runbook. All clients and data are invented.

## Try it

1. Open the page. The queue is sorted by time left on each deadline. **INC-4101** (Copperline Retail) is open: the check *Every order line is in the report* says **Fail** and Harbor Point is missing from the store table.
2. Press **Diagnose**. It names the cause and lists the order lines that were dropped. The **Proposed** column shows the one setting to change.
3. Press **Test on a copy**. All four data checks pass and Harbor Point appears. The live report is unchanged. Then press **Apply and re-run**.
4. Press **Close ticket**. It is refused, because the client has not been told. Press **Draft client update**, then **Close ticket** again. The runbook gains an entry.
5. Try **INC-4102**, **INC-4103** and **INC-4104**: a renamed source column, totals counted twice, and late corrections that were skipped. **Reset demo** starts over.

## Why it is built this way

- One loader is steered by a control table, so most repairs are a settings change that can be tested before it goes live, with no new code.
- The cause is worked out by code from the failed run and the rows themselves. A wrong guess cannot pass, because the data checks compare the report with the source system.
- A ticket cannot close until the checks pass and the client has an update written after the fix.
- A language model may word the client update. Code writes the sentence with the report total itself. It rejects the model's text if it quotes a figure, uses technical terms or claims a fix that has not happened, and a plain template is used instead. The screen says which you are reading.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), plain HTML and JavaScript front end.
- The loader runs real SQL on an in-memory SQLite database: a raw layer (bronze), a cleaned layer (silver) and a star schema with a store dimension and a sales fact table. It follows the pattern used with Azure Data Factory, Databricks and Fabric but does not run on any of them.
- Tests: pytest covers each of the four failures from broken to repaired, the order of the ticket steps and the checks on the model's text.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: sign-in, storage (state resets on restart and visitors share it), real alerting.

```sh
docker build -t support-desk . && docker run -p 8080:8080 support-desk
```
