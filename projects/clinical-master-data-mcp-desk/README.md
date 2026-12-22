# clinical-master-data-mcp-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://clinical-master-data-mcp-desk-demo.tanglement.dev

![supplier golden records and an AI tool call](docs/screenshot.png)

A company running clinical trials wants AI tools to answer questions from its own systems. The same supplier is spelled three ways, not everyone may see everything, and auditors want proof that each access change was tested. This desk cleans up the supplier list, lets each person's AI tool reach only what their role allows, and releases an access change only with test results and the right approval. All data is invented.

## Try it

1. Under **Signed in as** pick **Marcus, finance analyst**, under **Tool** pick **supplier_spend** and press **Call tool**. You get 0 rows: no supplier has been approved yet.
2. Press **Approve all safe matches**, then **Call tool** again. Three suppliers come back. Two that share a name but not a tax ID stay out until a person approves them.
3. Pick **Priya, clinical operations analyst** and **supplier_bank_details**, then press **Call tool**. The server refuses and the audit trail records it.
4. On **CHG-119** press **Run tests**, then **Release**. Tests fail, so the release is refused.
5. On **CHG-120** press **Run tests**. Set **Approver** to **Tom, IT change owner** and press **Release**: refused, because Tom wrote the change and it touches trial data. Set it to **Elena, quality assurance**, press **Release**, then **Download evidence pack**.

## Why it is built this way

- AI tools read approved golden records only, and every answer says how much spend was left out, so a partial total cannot pass as a full one.
- Records merge on tax ID, not on a similar name. A wrong merge pays or reports the wrong organisation.
- The server checks the group on every tool call. Hiding a tool from the list is not the control.
- Test results carry a fingerprint of the policy they ran against. If the live policy changes, they are stale and cannot release anything.

## Technical details

- Python 3.11 and FastAPI, with one JavaScript page. State is in memory, one copy per browser tab, and resets on restart.
- `POST /mcp` speaks MCP over HTTP with JSON responses: `initialize`, `ping`, `tools/list`, `tools/call`. The bearer tokens `demo-clin`, `demo-fin` and `demo-help` stand in for a directory sign-in.
- `mdm.py`: matching rules. `policy.py`: group to tool assignments, the tests and the Terraform shown for each change. `store.py`: approvals, release rules and the hash-chained audit trail.
- Tests (pytest): matching, golden-only answers, per-group tool access, bad MCP requests, failed, stale and unapproved releases, the audit chain and the evidence download.
- Not included: a real Okta tenant, a data warehouse, a language model, applying the Terraform, streaming MCP transport.

```sh
docker build -t clinical-master-data-mcp-desk . && docker run -p 8080:8080 clinical-master-data-mcp-desk
```
