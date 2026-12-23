# campaign-handoff-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://campaign-handoff-desk-demo.tanglement.dev

![the workstream screen with MLR review marked as the slowest handoff](docs/screenshot.png)

A media agency that runs drug campaigns passes each one from team to team, and time is lost between them. This demo reads a task export, shows which handoff is slowest and who is overloaded next week, and puts a checklist in front of the slowest one: medical, legal and regulatory (MLR) review. All campaigns, people and numbers are invented.

## Try it

1. Open the page. Under **1. Where work waits**, **Slowest handoff** reads *MLR review*, and its row is shaded in the stage table.
2. Press **2. Who is overloaded**, then **Recommend moves**. Two tasks move to people who have the skill and the hours, and one person is listed as **Escalate** because nobody else can take the work.
3. Press **3. Fix the handoff**, then **Reset sample data**, then **Campaign 25: Physician email, wave 1**. **Send to MLR review** is disabled.
4. Press **Mark fixed** on both failed items, then **Send to MLR review**. The piece reads *Sent to MLR review.*
5. Press **Write the SOP** for the written steps and the two measures to watch afterwards.

To use your own data, go back to **1. Where work waits**, press **Download sample CSV** to get the column layout, choose your file and press **Analyze export**.

## Why it is built this way

- Waiting and working are counted apart. A stage that is slow to start needs a different fix from one that is slow to finish.
- Moves are whole tasks, only to someone with that skill and enough free hours. When there is no such person the screen says so instead of spreading the overload.
- The server refuses to send a piece that fails a check. The disabled button is only a convenience.
- The expected gain counts only past send-backs that a checklist item covers, and is labelled as an estimate.

## Technical details

- Python 3.12 and FastAPI (`/docs`), one static page in plain JavaScript, no database.
- The sample export is generated from a fixed seed. Uploaded CSV is limited to 1 MB and 5,000 rows, parsed in memory and not stored.
- The checklist records which items are present. It does not read the creative itself.
- Submissions are held in memory, shared by all visitors, and reset on restart.
- Tests (pytest) cover the findings, CSV refusal, the move rules, the send block and the gain estimate.
- Not included: sign-in, a connection to a work-management tool, a language model.

```sh
docker build -t campaign-handoff-desk . && docker run -p 8080:8080 campaign-handoff-desk
```
