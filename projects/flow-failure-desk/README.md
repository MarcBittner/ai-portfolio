# flow-failure-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://flow-failure-desk.demo.tanglement.ai

![the support desk with one failed flow open](docs/screenshot.png)

A team that supports Power Platform apps for several customers gets the same call in many forms: "the flow stopped working". Pressing Resubmit can make it worse, for example by writing every invoice twice. This desk shows why each run failed, makes the fix in a Test copy, replays the failed runs and only then lets the fix go to Production. All customers, flows and runs are invented.

## Try it

1. In **Open support cases**, press **Harbor Dental Group: Approved invoice to accounting**. You see the failed step, the cause and two blocking flow checks.
2. Press **Resubmit as it is**. All 3 runs fail again and 3 duplicate rows are written.
3. Press **Apply fix in Test**. You see the lines that change in the flow definition.
4. Press **Replay failed runs**. All 3 succeed with no duplicate rows.
5. Press **Promote to Production** for the release note and a draft update to the customer. Then try **Brightwater Homes**, a Copilot agent that has nothing to say when an order number is wrong.

## Why it is built this way

- The errors come from running the flow definition, not from stored text. Change the definition or the environment and the result changes.
- Retry alone is not enough for the invoice flow. The row is written before the call that fails, so the fix also updates by invoice number. A test proves that retry without it still duplicates.
- Promotion is checked on the server. Any blocking flow check, failed replay or duplicate row refuses it.
- Some causes are not in the flow. An expired connection or a missing security role is shown as an environment change with a named owner, and as a manual step in the release note.

## Technical details

- C# on .NET 8, ASP.NET Core minimal API, one static page. No database and no stored visitor state.
- Flow definitions follow the shape of cloud flow JSON (triggers, actions, `runAfter`, `retryPolicy`) in a reduced form. A small runner executes them against a simulated environment.
- Tests (xunit, run in CI) cover: every case fails as reported and passes with the fix, promotion is refused without the fix, duplicates, the definition diff and the agent reply.
- Not included: a connection to a real Power Platform tenant, Power Apps screens, desktop flows, or sending anything. Diagnosis is rules for the five failures shown, not a language model.
- Run it: `docker build -t flow-failure-desk . && docker run --rm -p 8080:8080 flow-failure-desk`, then open http://localhost:8080.
