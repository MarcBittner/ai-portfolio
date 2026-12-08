# iac-attack-path-backlog

Can someone on the internet reach the health data? This reads a Terraform repo the way a red team would, shows each
route from the internet to sensitive data, and ranks the fixes by how many routes each one closes.

**Live:** https://iac-attack-path-backlog.demo.tanglement.ai

![screenshot](docs/screenshot.png)

The sample repo describes a made-up teletherapy service: a booking host, a support assistant built on a model, and
stores tagged `phi` or `pii`. Nothing in it is a real system.

## Try it (about three minutes)

1. The page opens already scanned. Read the first two attack paths and press **Explain as the attacker**.
2. In the backlog, press **Preview fix** on B1. Check the diff and the path count, then **Approve**.
3. Under bug bounty triage, pick **Report with planted instructions** and press **Triage report**. The planted text is
   removed before the model sees it, and the severity does not move.
4. Switch to **after hardening**: no paths. Press **Run the checks** at the bottom.

## Why it is built this way

- **Offense sets the order.** A high-severity setting on no path ranks below a plain one that opens health data. Every
  fix is simulated and the paths are counted again, so "closes 4" is a measurement of the model of the repo.
- **Code decides, the model explains.** Findings, severity and ranking never come from a model. Model text that adds a
  number, drops one or talks about something else is replaced by a code-written sentence, and the page says which.
- **Bug reports are hostile input.** The model may only answer with a backlog id. Disagreement with the code matcher is
  shown as "needs review".
- **The blue team gets something too.** Each finding says what to alert on while the fix is queued.

## Run it

```sh
pip install -e .[dev]
uvicorn attackpath.api:app --port 8080
python -m attackpath.evaluate
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to turn the model on. Without it everything still works and is
labelled as written by code.

## Limits

- The parser reads a subset of HCL: no modules, variables are not resolved, `count` and `for_each` are not expanded.
- Network reachability is simplified to security groups and public flags. Route tables, NACLs, SCPs, bucket policies and
  permission boundaries are not read.
- Only the checks listed in `checks.py` exist. This is not a full CIS scan.
- The labelled samples were written with the checks. They catch regressions and say nothing about accuracy elsewhere.
- Approving a fix changes an in-memory copy only.

## Technical details

- Python 3.11, FastAPI, one static page. No database; the client sends the approved fixes with each request.
- `hcl.py` parser, `repo.py` lookups, `graph.py` attacker moves and path search, `checks.py` rules mapped to CIS AWS
  Foundations Benchmark v3.0.0 where a control exists, `backlog.py` simulate-and-recount ranking, `ai.py` model calls.
- Score: severity base + 6 x sensitivity weight of the paths the fix closes (PHI 10, PII 7) + 15 x paths it sits on.
- Techniques are labelled with MITRE ATT&CK ids; the assistant route uses MITRE ATLAS AML.T0051.
- `eval-report.md` is the output of `python -m attackpath.evaluate --write eval-report.md`.
