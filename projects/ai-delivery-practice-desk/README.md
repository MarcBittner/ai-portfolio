# ai-delivery-practice-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![team standards screen](docs/screenshot.png)

When each team adopts AI coding assistants its own way, the results depend on who leads the team. This desk is for the engineer who owns that problem. It keeps one written standard for Claude Code, GitHub Copilot, Codex and Atlassian Rovo, shows which teams have drifted from it, holds work at each step until its check passes, scores new tools the same way every time, and reports adoption and cost per project. All teams, projects and figures are invented.

## Try it

1. Press **Reset sample data**. On **Team standards**, one of five teams is on the standard, and the Fan Mobile App file shows three gaps, including a local line that allows merging without review.
2. Press **Generate from standard**. The panel reads **No gaps** and the top tile becomes 2 of 5.
3. Open **Work gates** and press **Check gate and advance W-101**. It is blocked. Add two lines to its spec, starting `AC1:` and `AC2:`, and press the button again. It moves to *plan*.
4. Open **Tool trials**. Set **Works with any assistant weight** to 90 and press **Recalculate decisions**. The test generator goes from *Hold* to *Drop*. The ticket closer stays *Drop* at any weight because it fails a hard gate.
5. Open **Project report**, press **Report APP**, then **Draft status report**. Read the forecast and risks, type a name in **Approved by** and press **Approve report**.

## Why it is built this way

- One standard generates each assistant's instruction file. Changing tools means generating a different file, not rewriting the rules.
- Every rule line carries its version, so a file that is missing a rule, behind, reworded or adding its own instruction is named exactly.
- Gates and tool decisions are plain code. Two people with the same evidence get the same answer, and a failed hard gate cannot be outweighed by a high score.
- The status report is a draft that names its source board. A person corrects and approves it.

## Technical details

- Python 3.11 or later and FastAPI (`/docs` lists the API), with one HTML page in plain JavaScript.
- `standards.py` renders and checks instruction files, `gates.py` moves work items, `trials.py` decides adopt, hold or drop, `reports.py` forecasts and lists risks.
- The forecast divides the items left by the mean, best and worst weekly throughput of the last six weeks.
- Tests cover file generation and drift, each gate, each decision class, the report draft and approval.
- Not included: sign-in, reading files from real repositories, live connections to assistants or trackers, and calls to a language model. Data lives in memory, resets on restart and is shared by visitors.

```sh
docker build -t practice-desk . && docker run -p 8080:8080 practice-desk
```
