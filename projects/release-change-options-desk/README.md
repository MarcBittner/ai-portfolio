# release-change-options-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://release-change-options-desk-demo.tanglement.dev

![release plan and options screen](docs/screenshot.png)

A delivery lead is tailoring a new product for a large client. There are three releases, four specialist teams and one test environment that they all share. Something changes: the client's billing sandbox is late, or they ask for more. This desk shows which dates move, what it does to cost and margin, which option to recommend, and whether a release is ready to launch. All data is invented.

## Try it

1. The page opens with **Client billing API sandbox arrives 4 weeks late** ticked. Under **2. Release plan if nothing else is done**, R2 reads **4 weeks late** and R3 **3 weeks late**.
2. Under **3. Options for the client**, **Narrow the releases that slip** is recommended at 3 release weeks late. Tick **Client asks for a supervisor dashboard in the pilot** and each option gains a **Change order** of $52,000.
3. Press **Draft note**. The note states what changed, the dates and the change order.
4. Press **Check and approve** with **Reviewed by** empty: it is refused. Type a name and press it again: **Approved**.
5. Under **5. Release readiness**, press **Check readiness**: **Not ready**, with four reasons. Fill **Launch decision owner**, set **Tests passed (%)** to 97 and **Open critical defects** to 0, tick **Rollback rehearsed**, and press it again: **Go**.

## Why it is built this way

- Dates come from a weekly capacity schedule, not typed estimates, so a late dependency moves everything that really depends on it.
- Releases take the shared test environment one at a time. That is often what turns one slip into two.
- A model may write the opening sentences of the client note, but never a date or an amount. Code writes those, and rejects an opening that states a figure or claims nothing moved when something did.
- Nothing is sent. A named person has to approve the note, and the figures are checked again after any edit.

## Technical details

- Python 3.11 and FastAPI (`/docs`), one HTML page with plain JavaScript, no database. Each request recalculates from the ticked changes.
- **Download backlog (Jira CSV)** gives the backlog for the chosen option, with release, team, estimate and blockers.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when the opening fails its check, the note is a fixed template and the screen says so.
- Tests cover the schedule, the shared environment, the money, the note checks, readiness and the export.
- Not included: sign-in, saving, a live Jira connection, editing the backlog. Work is planned in whole weeks.

```sh
docker build -t release-change-options-desk . && docker run -p 8080:8080 release-change-options-desk
```
