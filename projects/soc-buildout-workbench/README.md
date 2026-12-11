# soc-buildout-workbench

The detection side of standing up an in-house security operations center, as one small app. Endpoint, identity-provider and cloud audit logs arrive from three tools, each with its own field names. This workbench onboards them into one normalized schema with checked field mappings, turns a short threat report into an ATT&CK-mapped detection, backtests it, tunes out false positives, scores it against the SOC's rollout criteria (recall, precision, alerts per day), and previews the detection-as-code change that would ship it.

**Live:** https://soc-buildout-workbench.demo.tanglement.ai

Everything in it is synthetic: one day of endpoint, sign-in and cloud audit logs with three planted attacks and the harmless look-alikes that set off naive rules (a software-deploy tool running encoded PowerShell, a VPN gateway that makes many users appear to fail from one address, a nightly key-rotation job).

## What to try (about three minutes)

1. **Onboard the sources.** Press *Onboard all three sources*. For each one a model proposes how the raw fields map to the normalized schema. Code checks that every mapped field exists, none is used twice, and the values have the right shape; if the model's mapping is refused, a rule-based mapping is used and the page says so. Then press *Try a wrong mapping* on any source: it is refused with the reason.
2. **Draft a detection.** Pick a threat report, or edit the text, and press *Draft detection*. The model writes a rule and an ATT&CK technique id; code validates both. The rule is shown as SPL, KQL and SQL, from the same definition.
3. **Backtest.** Press *Backtest on the training day*. The first draft finds every planted attack, and also fires on the look-alikes, so precision is low.
4. **Try to open the pull request now.** Press *Preview the pull request*: it is refused, with the scorecard showing which criterion fails.
5. **Tune.** Press *Tune*. A search keeps only the edits that improve the score without losing an attack (for example, ignore alerts whose parent process is the software-deploy tool), then checks the result on a different day it never saw.
6. **Score and preview.** *Score against rollout criteria* shows recall, precision and alerts per day. Now *Preview the pull request* produces the detection file with its ATT&CK tag, the SPL and KQL, a test, and the description. Nothing is pushed anywhere.
7. **Evaluation** runs all three detections end to end and prints a before and after table.

## Why this fits a cybersecurity operations lead

Building a SOC in-house is mostly this loop, repeated per source and per use case:
- **Log onboarding and normalization.** Each new source gets a field mapping that is validated before it is trusted, so parsing gaps show up at onboarding, not during an incident.
- **Detection engineering aligned to ATT&CK.** Rules are written once and rendered as SPL, KQL and SQL, so the logic survives a SIEM change.
- **Alert tuning with evidence.** Each tuning edit has to raise precision without losing a planted attack, and is checked on a day it never saw, which is how false positives come down without blind spots.
- **Service metrics as a release gate.** A detection does not ship until recall, precision and alert volume meet the bar, the same numbers a SOC reports on.
- **Detection as code.** The output is a reviewable change with its ATT&CK tag, queries and test, not a console click.

## Why it is built this way

- **The model proposes, code decides.** Field mappings and rules come from a model but run only after validation against the real sample record and a closed vocabulary. Bad output falls back to a deterministic path, and the page shows which one answered.
- **A rule is judged by replay.** Quality is measured against an answer key the rule cannot read, and look-alikes are counted separately from noise, because that is where alert volume comes from.
- **Success criteria are written down first.** Recall, precision and alerts per day are fixed up front and computed on a day the rule was not tuned on. A pull request that does not meet them is not built.
- **Tuning cannot memorise.** Exclusions are limited to parent process, network type and self-targeting; no per-user or per-address allowlists, which would pass the replay and fail the next day.

## Run it

```
docker build -t soc-buildout-workbench .
docker run -p 8080:8080 -e PORT=8080 soc-buildout-workbench
# optional model: -e LLM_GATEWAY_URL=https://<gateway>
```

Without Docker: `pip install -e ".[dev]"`, then `uvicorn pilotdesk.api:app`, `pytest -q`, and `python -m pilotdesk.evaluate`.

## Technical details

- Python 3.11, FastAPI, one static page. Events live in an in-memory SQLite table per session (200 sessions kept), rebuilt from a seed on demand. Non-root container on `$PORT`, health at `GET /health`, 256 MB.
- **Sources.** `edr` (process events), `idp` (sign-ins), `cloud` (audit calls), each generated in a vendor-style shape with extra fields that are not part of the schema. About 1,100, 850 and 500 events a day. Normalized schema: ts, source, user, host, src_ip, net (corp, vpn, external), action, outcome, process, cmdline, parent, target, plus a derived `self_target`.
- **Onboarding.** `normalize.validate_mapping` checks required fields per source, that each raw field exists, no raw field is used twice, `ts` is numeric and `src_ip` parses as an address. Values are normalized in code (sign-in outcome, cloud error code to outcome, network type from address).
- **Rule.** `{source, where[{field, op, value}], group_by, window_s, min_count, distinct_field, min_distinct}` with operators eq, ne, in, not_in, contains. `rules.compile_sql` builds a bound-parameter tumbling-window `GROUP BY ... HAVING` query; `render_spl` and `render_kql` print the same rule for display only (not executed here).
- **Scoring.** An alert is an attack alert when at least half its events belong to a planted incident of that technique, a decoy alert when at least half are look-alikes, otherwise noise. Precision is attack alerts over alerts for this technique; recall is planted incidents with at least one attack alert.
- **Tuning.** Greedy, up to four edits, kept when F1 rises and recall does not fall. Candidates: exclude parent, network type or self-targeting values seen only in false alerts; require 5 to 20 distinct users; raise the count. Scored on a second day with different addresses, hosts and timing.
- **Model path.** `LLM_GATEWAY_URL` points at the shared OpenAI-compatible gateway, temperature 0, `x-visitor-id` set. A drafted rule must use a known ATT&CK id whose data source matches, an onboarded source, and on the training day find at least one planted incident with at most 25 alerts.
- **Rollout criteria.** Source onboarded with every required field, ATT&CK id matches the source, recall at least 0.8 and precision at least 0.7 on the new day, at most 10 alerts a day.
- **Eval.** `python -m pilotdesk.evaluate`: onboards the three sources, tunes each template detection on the training day and scores it on the new day. Gate: precision at least 0.9, recall at least 0.7, wrong mappings refused. The data generator and the templates share an author, so this shows the loop works on a different day, not that it covers attacks nobody thought of.
- **Limits.** Single-source threshold rules only; no sequences, no per-entity baselines; SPL and KQL are rendered but not run against Splunk or Sentinel; the pull request is a preview. The small CPU fallback model often fails the JSON checks, in which case the rule-based path answers.
