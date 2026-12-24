# agent-write-preflight

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://agent-write-preflight-demo.tanglement.dev

![main screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-write-preflight/docs/screenshot.png)

![one tool: the form beside the API, the gate and what happened](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-write-preflight/docs/detail.png)

A company that lets an AI agent write to its ServiceNow system has a problem it does not see. Many of its rules live on the
form that people fill in. An agent does not use the form, so it skips those rules, and it sets off the scripts behind the
table. This tool reads the exported rules and the agent's tool list before the agent goes live. It shows which rules each tool
skips and what else each write sets off, and it writes the files that repair it. The sample company and its data are invented.

## Try it

1. Press **Check the sample agent**. A table appears with one row for each of six tools. The sentence above it says that 2 of 6
   tools can do something people are not allowed to do on the form.
2. Press **resolve_incident** in the table. The columns (stacked on a phone) **A person on the form** and **The agent through the API** show that
   Close code and Close notes are mandatory for people and skipped by the agent. Press **Let the agent do it**. It resolves
   INC0010023 without notes. 14 other tickets close and 14 e-mails go out, as predicted.
3. Press **Put the gate in front** and **Let the agent do it** again. The first call is refused and names the two fields. The
   agent sends them, and the gate asks for a person: 14 tickets, 14 people. Press **Link one more ticket**, then **Approve**.
   The approval no longer fits: "approved for 14 tickets, now 15". Press **Approve** again and the write goes through.
4. Press **update_server_record**. A script is missing from the export, so the verdict is "do not connect". Press
   **Show the script**, **Use this script** and **Check again**. The verdict becomes "needs a gate".
5. Press **Use your own export**, choose **Update set XML** and **Tool list JSON**, and press **Check my files**. Two sample files
   are there to download first. The **3-minute tour** button walks through these steps.

## Why it is built this way

- **What the tool saw but could not read is not rated "ready".** A script that is not in the export, a table name built at run
  time or a flow ends in "could not read". A write tool that depends on such a script gets "do not connect", and so does one
  whose table has no rule in the file. The limit: it cannot list a rule that was never put into the export.
- **The prediction is tested by running the scripts.** One part of the code reads the scripts. A separate part, with its own query
  parser, runs them in a small sandbox. The page compares both. A test does the same with random rule sets and fails when
  an effect happens that was neither predicted nor listed as unread. The limit: the sandbox is a stand-in written for this
  project, so agreement with it is not agreement with ServiceNow.
- **An approval is for one call, in the state a person saw.** It holds the arguments, the version of the record, the list of other
  records and the people who get a message. If one of these changes before the write, the approval is void. The gate offers no MCP tool
  that approves. The limit: a change on a real instance between the last check and the write is not caught.
- **Data policies first, the gate second.** A data policy is checked on the server, so it reaches API writes and not only the
  form. The report lists those to add. Test them on a development instance. The gate covers what a data policy cannot say: how many records one call may touch, and who must agree.

## Technical details

**Stack.** Python 3.11, FastAPI, the official MCP Python SDK (streamable HTTP), tree-sitter for JavaScript, V8 through mini-racer
with a limit of 2 seconds and 64 MB, SQLite in memory, React, TypeScript and Vite.

**How it is put together.** `exportxml.py` reads the update set. `conditions.py` turns encoded queries into trees that answer yes,
no or depends. `script.py` reads the rule scripts and `walk.py` follows them from rule to rule. `report.py` compares form and
server and writes the repair. `sandbox.py` and `kernel.js` are the stand-in for an instance. `gate.py` checks, predicts and asks,
and `mcp_server.py` serves it at `/mcp`.

**Form and server.** ServiceNow documents that UI policies apply to data entered on a form in a browser, and that data policies
apply to data from every source, web services included. This page of their documentation could not be opened while this was
built, so check it on your own instance. A field marked mandatory in the dictionary counts as held on the server, with the note
"confirm on your instance". A data policy that is switched off for SOAP gets the note "check on your instance".

**The agent.** With `ANTHROPIC_API_KEY` set, Claude acts through the Messages API with strict tool schemas (default model
`claude-opus-5-6`, which needs 30-day data retention; set `ANTHROPIC_MODEL` for another). If a safety check declines a request, the API may
answer with a fallback model. Without a key, a model behind `LLM_GATEWAY_URL` acts. Without either, a script acts. The page says which
one it is. All three make real MCP calls. The Claude path is tested against a stub, not against the live API.

**In a pipeline.** The exit code is 1 when a tool fails, 2 when a file cannot be read.

```
pip install .
preflight check --update-set us.xml --tools tools.json --account-roles itil --fail-on skipped-rule --out repair
```

Your tools must say what they write to. Add `_meta.preflight` to a tool, or pass the same entries by tool name with
`--bindings`: `{"table": "incident", "operation": "update", "lookup": "number", "fields": {"input": "field"}, "set": {"state": "6"}}`.
Without it the table is guessed from the name, and a guess is never "ready".

**In front of a development instance.** This runs on your machine and listens only there. `INSTANCE_USER` and
`INSTANCE_PASSWORD` work in place of the token.

```
INSTANCE_TOKEN=... preflight gate --update-set us.xml --tools repair/tools.json --gate repair/gate.json \
  --instance https://your-dev-instance.example --account-id <sys_id of the agent account>
```

It prints the MCP address for the agent and the command with which a person lists and approves requests. This was tested against
the sandbox, not against a real instance.

**What it reads.** UI policies and their actions, data policies and their rules, business rules, script includes, access rules and
their roles, notifications, fields, choices and table inheritance. In scripts: `current`, `previous`, `GlideRecord`,
`gs.eventQueue`, outgoing REST and SOAP calls, `setAbortAction` and `current.update()`. The page lists the query operators.

**What it ignores.** Rules that are not in your export, the product's own included. Flow Designer flows and workflows (listed as "could not read" when the export holds them), client scripts and
scripts in UI policies, access rules that decide by script or condition, before-query rules, rights of scoped apps, code of plugins outside the
export, default values of fields, import sets, scheduled jobs and assignment rules.

**What the tests cover.** The expected report was written by hand before the engine, in `tests/expected.yaml`. Other tests cover
encoded queries, data policies next to form rules, random rule sets, scripts that never end, the gate through a real MCP client,
stale and double approvals, hostile XML and uploads, the Claude agent, and the commands.

**Not included.** The sample update set was written by hand in the shape ServiceNow writes. It was not exported from an instance.
There is no sign-in and no connection from the page to an instance. Uploads up to 5 MB are read in memory and not kept. On a real
instance another user can still change a record in the moment between the last check and the write. Approvals live in memory and
end with a restart. This project is not made or endorsed by the owners of ServiceNow or Claude.

**Run it.** `docker build -t agent-write-preflight . && docker run -p 8080:8080 agent-write-preflight`
