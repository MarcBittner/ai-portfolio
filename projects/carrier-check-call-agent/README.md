# carrier-check-call-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://carrier-check-call-agent-demo.tanglement.dev

![loads, a finished check call and its run trace](docs/screenshot.png)

A shipper wants to know where its freight is. When a truck stops reporting, someone has to phone the carrier, write down the answer, and pass it on. This agent does that round: it asks, reads the reply, checks that the answer can be true, updates the load and tells the shipper. Anything doubtful waits for a person. The loads, carriers and people are invented, and the phone call is a text box where you play the carrier.

## Try it

1. Press **Reset sample data**, then **Call carrier** on load LD-4821. The agent asks where the truck is and when it will deliver.
2. Press **Clear answer**, then **Send reply**. The load turns **On time**, three checks pass, and the run trace lists each step.
3. Press **LD-5107**, tick **Shipper system is down**, press **Call carrier**, **Clear answer**, **Send reply**. The run stops at `send_update`. Press **Retry failed step**. Only that step runs again, and one update is sent.
4. Untick the box. Press **LD-5344**, **Call carrier**, **Impossible ETA**, **Send reply**. The call is **Held for a person** because the truck cannot cover the distance in that time. Press **Close without change**.
5. Press **LD-5620**, **Call carrier**, **No ETA**, **Send reply**. The agent asks a follow-up. Press **ETA only**, then **Send reply**.

## Why it is built this way

- The call is a LangGraph graph with its state saved in PostgreSQL. It can wait hours for a carrier or a reviewer, and a failed step resumes without phoning the carrier again.
- Rules read the reply first. A model is asked only for what the rules miss, because a small model got "tomorrow" wrong in testing.
- A model may not add a city the dispatcher never named, or a time when the reply gave none. Code checks the lane, the drive time and the load number before anything is saved.
- One update per call is enforced by the database, so a retry cannot tell the shipper twice.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), LangGraph with its PostgreSQL checkpointer, PostgreSQL 15.
- React 18 and TypeScript, built with Vite.
- One Docker image with its own PostgreSQL, or `DATABASE_URL`. Data resets on restart, and visitors share it.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it only the rules read replies.
- Tests run in CI against a real PostgreSQL: the reader, the checks, follow-up, review, and retry.
- Not included: real telephony or speech, sign-in, a road network (distances are straight lines).

```sh
docker build -t carrier-check-call-agent . && docker run -p 8080:8080 carrier-check-call-agent
```
