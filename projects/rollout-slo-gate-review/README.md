# rollout-slo-gate-review

![desk](docs/screenshot.png)

A small incident desk for a service that ships through GitOps on Kubernetes. When errors rise it answers four questions, and the AI only writes the last one:

1. Does this page someone? Multi-window burn-rate rules decide, so a seven-minute blip does not page and a slow leak becomes a ticket instead.
2. Which change did it? It ranks the recorded syncs, config merges and infrastructure events by time, service and scope, and shows why each decoy was not blamed.
3. Should the rollout go on? A canary-versus-baseline test says promote, hold or roll back. When no baseline is left it says to revert through Git.
4. What do we write down? A model drafts the blameless review. Code has already fixed every number and event id, and rejects a draft that cites an event that does not exist or states a number it was not given.

Nothing is executed. A proposed rollback or revert waits for a click, is simulated, and goes into an audit list.

**Live:** https://rollout-slo-gate-review.demo.tanglement.ai. All telemetry is synthetic and the service is fictional.

## Try it (about 3 minutes)

1. Open the page. The first scenario, a bad canary, is already analysed. Read the chart (canary pods in red), then the burn table: the fast-burn rule fires on both windows.
2. In "Which change?" see that the sync 14 minutes before onset is blamed, while a config merge, a scale change and a sync of another service are not, each with a reason.
3. Press **2. Approve the rollback**. The simulated effect and an audit line appear.
4. Press **3. Seven-minute blip**. The short window is over the limit and the long one is not, so there is no alert and nothing to approve.
5. Press **4. Slow leak**. A config merge 36 hours earlier is blamed and the alert is a ticket, not a page. A later deploy of the same service is not blamed because it came after the degradation began.
6. Press **5. Write the review**. The page says which model tier answered. The model is a small shared CPU model, so it is short; if it is busy or its draft fails the checks, you get the deterministic template and the page says so.
7. Open the **Eval** tab: 19 generated cases with known answers, per-class precision and recall, and a pass or fail gate.

## Why it is built this way

- The numbers that decide an alert, a blame or a rollback come from tested code. A model that invents a burn rate or an event cannot get it onto the page.
- Alert rules follow the multi-window multi-burn-rate pattern, because one window alone either pages on noise or misses slow burns.
- A change that happened after the degradation began is never blamed, however close it looks. That is the most common wrong answer in a real incident review.
- Remediation is proposed, approved by a person, simulated and logged, never executed on the model's say-so.

## Run it

```
./run.sh serve        # http://localhost:8080, set LLM_GATEWAY_URL for the model review
./run.sh eval         # prints per-class numbers, exit 1 if the gate fails
./run.sh test         # go test -race ./...
```

## Technical details

- Go 1.22, standard library only, one static binary on distroless, about 96 MB. The page is embedded with `embed`.
- `internal/burn`: burn-rate math and the three rules (14.4x over 1 h and 5 min, 6x over 6 h and 30 min, both page; 1x over 3 days and 6 h, ticket) for a 99.9% 30-day SLO; onset detection against a one-day baseline.
- `internal/correlate`: score = (0.45 time fit + 0.55 service fit) x scope fit x change-kind prior; time fit falls linearly to zero at a per-kind maximum lag (45 min for a sync, 48 h for a config merge); events after onset score zero; blame needs 0.60 and the top rank.
- `internal/gate`: one-sided two-proportion z test over the last 14 minutes; rollback at z >= 3, hold at z >= 1.5 or under 300 canary requests.
- `internal/sim`: deterministic telemetry (seeded generator, unbiased rounding) and the labelled corpus. Labels are fixed by construction, not read back from the code under test.
- `internal/llm`: calls the shared gateway (`LLM_GATEWAY_URL`, `/v1/chat/completions`), retries when busy, and falls back to the labelled template. `Validate` rejects numbers and `[E#]` citations that are not in the facts.
- The eval corpus is synthetic and built with clear margins; 1.000 means the rules behave as written, not that they would on production traffic.
- Endpoints: `GET /health`, `/api/scenarios`, `/api/analysis/{id}`, `POST /api/review/{id}`, `POST /api/approve/{id}`, `GET /api/audit`, `/api/eval`.
- Model reviews are cached in memory after the first model answer; a background task warms them at start.
