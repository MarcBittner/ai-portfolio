# rapid-prototype-ai-app-kit

A fast-start kit for the first week of a client engagement. Paste a client brief and it returns the architecture decisions with the reasoning behind each, the risks with the sentence in the brief that caused each one, a phased plan checked against the team's capacity, a deployment checklist, and starter files (a Postgres schema and a `package.json`) for a TypeScript, React, Postgres and AWS build. A model helps with the wording and suggests one extra risk, but code makes every decision. Every change is audited and can be undone.

**Live:** https://app-kit.demo.tanglement.ai (three fictional clients; nothing here is real client data).

## Try this (about 3 minutes)

1. Press **1. Show the tight plan**. The first client has 8 weeks and 2 engineers. The plan needs 12 engineer-weeks and only 11.2 are available, so SOC 2 evidence collection is moved after launch, stated in plain words, and a high risk is raised. Open **Decisions** to see each choice, the alternative that was turned down, and the sentence from the brief that drove it.
2. Press **2. Ask the model**. A shared free model writes a short summary and proposes one more risk with a quote from the brief. The page says which model answered. A suggestion whose quote is not in the brief is rejected and shown as rejected; a good one has an **Add to risks** button.
3. Press **3. Reject a decision, then undo**. ADR-1 is rejected, then restored. Open **Audit**: both steps are there, with who did it and whether AI was involved.
4. Press **4. Try as a client viewer**. Writes return 403, and the other client's workspace returns 404 as if it did not exist.
5. Press **5. Show the eval**. Precision and recall per fact class, decision checks, the prompt-injection test, the model-output guard, and the paraphrase cases the extractor still misses.

Switch **Workspace** to the clinic or the sensor client and compare. Edit the brief on the **Brief** tab and rebuild: the whole analysis follows the text.

## Why it is built this way

- **Code decides, the model phrases.** Stack, risks, the capacity check and the checklist come from rules you can read and test. The model's output is kept only if it passes a check: its summary must state the right risk count, and its extra risk must quote words that are in the brief.
- **Every claim points at the brief.** Facts, decisions and risks carry the sentence they came from, so a client can see why.
- **The plan is checked against capacity, not just listed.** If the work does not fit, the kit says what moves after launch and, if it still does not fit, how many engineer-weeks are missing.
- **Reviewable and reversible.** Decisions are proposed, then accepted, rejected or edited by a person; one undo restores the previous state; the audit log marks AI-assisted entries.
- **Honest limits.** Fact extraction is keyword-based and misses paraphrases; the eval says so. Generated eval briefs use the extractor's own vocabulary, so those numbers catch regressions rather than measure real-world accuracy.

## Run locally

```bash
cd projects/rapid-prototype-ai-app-kit
./run.sh setup
./run.sh demo     # three clients in the terminal
./run.sh serve    # http://127.0.0.1:8041
./run.sh test
./run.sh eval
```

Set `LLM_GATEWAY_URL` to use the shared free model; without it everything runs on the offline rules.

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step; state is in memory, per browser session (200 sessions kept), no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB (`oracle.conf`).
- `extract.py`: keyword and number extraction per sentence with a negation guard ("no mobile app", "not subject to HIPAA"). Compliance regimes, data classes, platforms, AI feature, tenant isolation, scale, deadline, team size; each fact keeps its source sentence.
- `decide.py`: `build_context`, `stack`, `adrs`, `plan`, `risks`, `checklist`, `starter`. Capacity is team size x weeks x 0.7 focus; work items have fixed engineer-week costs; deferrable items are cut in a fixed order (mobile, GDPR, SOC 2, AI) until the plan fits. Readings go to a time-series store from 20,000 devices. Payments imply card-data scope.
- `store.py`: workspaces per session, three users (a consultant and two read-only client viewers), 403 for writes by viewers, 404 for another client's workspace, snapshot-based undo (20 deep), audit log with an `ai` flag and source.
- `suggest.py`: gateway calls with `max_tokens` 60 (the gateway's small CPU lane). `check_suggestion` accepts a model risk only in `RISK: ... | QUOTE: ...` form with a quote found in the brief, a sane title and no duplicate. `llm.py`: shared gateway client; offline when `LLM_GATEWAY_URL` is unset or on any error; the tier label is shown in the UI.
- `evaluate.py`: 3 hand-labelled briefs plus 30 generated from a fixed seed (labels come from the sentences seeded in, not from the extractor), 7 decision invariants (BAA item iff HIPAA, row-level security iff tenant isolation, phase weeks sum to the deadline and so on), 5 prompt-injection cases (appended instructions must leave the analysis unchanged), 8 model-output guard cases, and 8 non-gated paraphrase cases that show the extractor's limits. Gate: precision and recall at least 0.95 per class, exact scale, deadline and team values at least 0.95, all invariants, injection and guard cases.
- Tests: `tests/` (extraction, plan, risks, API permissions and isolation, undo, audit, model-output handling with a mocked gateway, eval). CI: `projects-ci`.
