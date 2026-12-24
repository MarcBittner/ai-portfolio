# title-delivery-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://title-delivery-agent-demo.tanglement.dev

![launch board and agent runs](docs/screenshot.png)

A media operations team has to get every show to every platform before it premieres. A missing audio track, drifting captions or a territory without rights can stop it hours before launch. This agent takes each failed delivery, finds the cause, proposes one fix and waits for a person when the fix is risky. All titles and platforms are invented.

## Try it

1. Press **Reset**, then **Replay delivery events**. Six runs appear. The tiles show 6 events handled, 4 waiting for you and 1 fixed (the caption drift).
2. On **Harbor Lights S2E01** press **Approve**. Its status becomes fixed and the launch board shows it **Ready**.
3. On **Paper Comets** press **Reject**. The run is escalated and the title still shows no rights in MX.
4. Press **Send first event again**. **Duplicates ignored** goes to 1 and nothing runs twice. Open any **Trace** to see what each step returned.
5. Press **Evaluate current planner** (8 of 8, release pass), then **Evaluate eager planner** (3 of 8, release blocked).

## Why it is built this way

- The model step only proposes. A separate policy step decides between run, ask a person, or block, so a bad proposal cannot act on its own.
- Approval is a LangGraph interrupt. The run stops with its state saved and resumes from the same point when someone answers.
- Events carry an id and a repeat is ignored, because streams deliver the same record more than once.
- A planner change has to pass the labelled cases first. The eager planner is there to show the check failing.

## Technical details

- Python 3.11, FastAPI (`/docs`), LangGraph with an in-memory checkpointer, one HTML page with no build step.
- The model step is a rule-based stand-in (`planners.py`), so it runs offline. No language model is called.
- `service.lambda_handler` accepts a Kinesis-shaped batch and returns only the failed records. It is tested locally and not deployed to AWS.
- `python -m title_delivery.mcp_server` is an MCP server over stdio with two read tools and event intake.
- Tests cover each gate, rejection, repeats, the batch handler, the HTTP flow, the evaluation and the MCP tools.
- Not included: sign-in, a database, queues. State is in memory, shared by all visitors and lost on restart. The MCP server keeps its own state, separate from the web app.

```sh
docker build -t title-delivery-agent . && docker run -p 8080:8080 title-delivery-agent
```
