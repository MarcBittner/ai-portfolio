# firm-agent-blueprint

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://firm-agent-blueprint-demo.tanglement.dev

![how work moves through the firm](docs/screenshot.png)

A plaintiff law firm wants AI agents but does not know where its cases really wait or what to build first. This demo maps a year of closed matters, ranks six agents by the staff hours they return, runs the first one on a matter file, and shows who has stopped using it. The firm, clients, providers and data are invented.

## Try it

1. On **1. How work moves**, read the **Log shows** column: **Medical records requests** is mostly done by the case manager, not the paralegal the manual names, and most requests are sent back round. Change **Case type** to compare.
2. Press **2. What to build first**. Tick **Chronology drafter** next to **Records and bills chaser**. Cases per attorney and median days open change. Open **Agent spec: Chronology drafter** below the table.
3. Press **3. Run the first agent**, then **Run agent**. The Rivera matter is **Not ready for demand**: one bill is overdue, one provider was never asked, and two request letters are drafted.
4. Press **4. Check on closed files**, then **Check 40 closed files**. It shows the missing providers the agent caught and the one it missed.
5. Press **5. Who is using it**. The **Status** column names who stopped or never started, with the next action.

## Why it is built this way

- The map comes from the activity log, not the office manual, because an agent built for the written process misses the person who does the work.
- A language model only suggests provider names. A name counts only if it appears in the note word for word, and code decides what is missing. With no model, name rules run and the screen says so.
- Revenue per matter stays flat in the plan. Saved time adds capacity; it does not raise a fee.
- The closed-file check reports misses. It cannot read a nickname such as "the MRI place".

## Technical details

- Python 3.11 and FastAPI, with a plain HTML, CSS and JavaScript page. No database: the data is generated in code from fixed seeds.
- `firm.py` builds the log, `analysis.py` maps it and costs the agents, `agent.py` reconciles a matter file, `adoption.py` flags stalled users.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. It is optional.
- Tests cover the workflow map, plan arithmetic, the agent's statuses, rejected model names, model failure and the closed-file score. The closed files were written for this demo, so the score shows how the rules behave, not how they would do on real files.
- Not included: sign-in, document reading, a real case management system, sending anything.

```sh
docker build -t firm-agent-blueprint . && docker run -p 8080:8080 firm-agent-blueprint
```
