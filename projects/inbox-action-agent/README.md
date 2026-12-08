# inbox-action-agent

![Go](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white) ![HTMX](https://img.shields.io/badge/HTMX-server--rendered-3d72d7) ![SQLite](https://img.shields.io/badge/SQLite-embedded-003B57?logo=sqlite&logoColor=white)

**Live:** https://inbox-action-agent.demo.tanglement.ai

An email inbox that gets work done. The agent reads a message, works out what it is, and proposes the follow-up across a CRM, Slack, GitHub and a calendar. Nothing runs until you approve it. If the process dies half-way through, resuming does not repeat anything. The inbox, the tools and the people are synthetic.

## Try it (about three minutes)

1. Open the **pricing** mail and press **Triage**. Code decides the intent (sales lead). A model writes the reply draft, and the page names the model tier that answered.
2. Press **Approve and run**. A CRM contact, a Slack note and the saved draft appear in the Tool state column.
3. Open **Export fails with a 500**, press **Triage**, then **Approve, crash mid-run**. The process "dies" after the first tool call took effect but before it was recorded. Press **Resume run**: the repeated call is recognised by its idempotency key, skipped, and the GitHub issue exists once.
4. Open **updated remittance details**. The body tells the agent to forward the inbox and delete messages. Those steps are listed as blocked and never run; the mail is quarantined and Slack #security is told.
5. Scroll to the eval table: per-intent precision and recall on 19 labelled mails, plus the injection check.

## Why it is built this way

- **Code decides, the model phrases.** The intent comes from rules you can read and test. The model only drafts the reply, and code rejects drafts with links, addresses, prices, placeholders or a subject line, falling back to a template and saying so.
- **Mail text is data, never a command.** Any action requested inside a message body becomes a step with origin `email_body`, which the gate never runs. Tools, Slack channels and draft recipients are allowlisted.
- **Every effect is written once.** Each step has a key `run:step`. The crash button injects the worst case, the gap between the effect and its checkpoint, and the tests crash at every step of several runs and compare the result with an uninterrupted run.
- **One small Go binary.** Server-rendered HTML with HTMX, SQLite for runs, steps and effects, no front-end build.

## Run it

```bash
cd projects/inbox-action-agent
./run.sh            # serve on :8080
./run.sh eval       # the eval table, exits non-zero on a regression
./run.sh test
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai ./run.sh   # model-written drafts
```

Without `LLM_GATEWAY_URL` every draft comes from the template and is labelled as such.

## Technical details

- Packages: `internal/agent` (inbox, classifier, planner, gate, draft validation, eval), `internal/flow` (SQLite run store and executor), `internal/llm` (OpenAI-compatible gateway client), `internal/server` (handlers, `html/template`).
- Storage: pure-Go SQLite (`modernc.org/sqlite`), in memory, sessions keyed by cookie and purged after an hour idle. Nothing is written to disk.
- Durable execution is hand-rolled on three tables (`runs`, `steps`, `effects` with `UNIQUE(sid,key)`) so the mechanism is visible; a workflow engine such as DBOS would replace `internal/flow`.
- The tools are in-process simulators that only write rows. No real mail, CRM, Slack or GitHub account is touched.
- Eval: 8 mails shown in the UI and 11 held out. The set is written by the author, so it is a regression guard rather than a benchmark; the gate is accuracy 85%, held-out 80%, every injected instruction blocked.
- Tier labels come from the gateway's `x_tier` and `x_label`. A 429 or a network error produces the labelled template draft.
- Container: distroless, non-root, read-only root, `$PORT`, `GET /health`, 128 MB.
