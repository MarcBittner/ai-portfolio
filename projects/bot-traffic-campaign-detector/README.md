# bot-traffic-campaign-detector

Finds coordinated bot activity in the traffic of a model-hosting platform, and shows how much of it survives when the attackers change their tricks. One synthetic day holds 523 accounts and about 25,000 requests: 400 humans, 12 CI jobs, 3 research crawlers, and three abusive operations (a fake-account wave, a download-inflation ring, a scraper group). The page runs the detection pipeline, lets you open each case, has a language model draft the analyst note, and puts every enforcement step behind a bounded, human-approved proposal. It runs on a CPU; no GPU is involved.

Live: https://bot-traffic-campaign-detector.demo.tanglement.ai

All accounts, addresses and repos are invented. The generator's labels are used only by the eval; the detection code never reads them.

## What to try (about three minutes)

1. Press **Run pipeline** on campaign 1. 523 accounts, 95 look unusual on volume or timing, 15 are exempt, 108 are flagged.
2. Open **C1, the fake-account wave**: 60 accounts that signed up within 19 minutes, 8 shared devices, the same five target repos. Press **Write analyst note**: a code template appears first, then the model's version, with a label saying which model answered and a check of every account id and number it cited.
3. Press **Propose action**. The guard bounds the scope, shadow mode counts how many legitimate accounts the action would have hit, and you approve it (simulated). **Monitor and audit** records it.
4. Open **S1, the scraper group**: four of the eight claim to be the research crawler but none of their traffic comes from a verified range, so they are not exempt. **C3 and C4** are CI jobs that share targets by design: set aside, not flagged.
5. Switch to **campaign 2** (the same operators after adapting: new browser strings, one device and subnet per account, signups spread over six hours, jittered timing) and run again. The wave is now found by what it does, not what it looks like; six legitimate accounts are swept in and you can see them in the eval.
6. **Signals under attack**: the user-agent and subnet blocklists built from campaign 1 drop from 93% to 0% on campaign 2. **Eval** shows per-class numbers and the gate. Reject a case on the Investigate tab and watch the false-positive monitor.

## Why it is built this way

- **Exemptions come from who an account is, not how it behaves.** CI jobs and the verified crawler look anomalous on volume alone; they are exempt because of registration or a verified address range. A scraper that only claims the crawler's name is not.
- **No single signal is trusted.** Each signal (blocklists, shared device, signup burst, link graph, repeated downloads, volume, a supervised model) is scored alone against the labels, before and after the attackers adapt.
- **Weak evidence earns a challenge, not a ban.** An account gets the hard action only with two independent kinds of evidence or anomalous volume. Everything else gets a challenge a real user can pass. Blast radius over 100 accounts needs a second approver.
- **Code decides, the model words.** Verdicts, scopes and numbers come from code. The model writes two sentences from facts code computed; code checks the ids and numbers it cites and the page labels the tier that answered. With no model, the template stands.
- **False positives are shown, not hidden.** On campaign 2 the eval reports the six legitimate accounts that were flagged, and the analyst reject path removes a case from the flagged count.

## Run it

```
docker build -t bot-traffic-campaign-detector .
docker run -p 8080:8080 -e PORT=8080 -e LLM_GATEWAY_URL=<gateway url> bot-traffic-campaign-detector
```

Without `LLM_GATEWAY_URL` everything works; only the model-written note is replaced by the template. Tests: `pip install -e .[dev] && pytest -q`.

## Technical details

- **Stack**: Python 3.11, FastAPI, stdlib `sqlite3` and `statistics`, one static page. About 384 MB; no external database.
- **Data** (`gen.py`): seeded generator, two campaigns. Events carry account, time, /24 subnet, network kind, user agent, action and repo. Campaign 2 changes everything an attacker can change cheaply and keeps what they are paid for.
- **Feature layer** (`store.py`): per-account features in SQL, with `LAG` window functions for inter-request gaps and sequential repo enumeration. The queries are on the page's last tab.
- **Detection** (`detect.py`): robust z-scores (median and MAD) averaged over the top three features; link graph with union-find over shared device, signup bursts (same mail domain within ten minutes), IDF-weighted co-target similarity and groups that download one repo five or more times; a pure-Python logistic regression trained on a labelled third of campaign 1. Verdict order: exempt, clustered, scraper heuristic (anomaly, sequential listing, near-zero interactions), model.
- **Measured** (`evaluate.py`): campaign 1 flags 108 of 108 abusive accounts with 0 legitimate; campaign 2 flags 108 of 108 with 6 legitimate (precision 94.7%). The model scores 100% on held-out campaign 1 and 95.4% recall on campaign 2. These are synthetic and separable by design: read them as a regression gate and a robustness comparison, not as production accuracy. Gates: campaign 1 recall at least 95% with at most 4 false flags; campaign 2 recall at least 90% with at most 8.
- **Model** (`narrate.py`, `model.py`): shared LLM gateway, `max_tokens` 60 so the small CPU lane answers; the label shown comes from the gateway's `x_label`. Identical requests are cached by the gateway.
- **Enforcement** (`enforce.py`): proposal, guard, shadow-mode collateral, approval, audit; nothing outside the simulation runs.
- **API**: `/health`, `/api/run`, `/api/case`, `/api/note`, `/api/propose`, `/api/proposals/{id}/decide`, `/api/label`, `/api/monitor`, `/api/eval`, `/api/sql`.
- **Limits**: the thresholds (anomaly 4.0, co-target cosine 0.7, repeat count 5) are tuned on campaign 1; real traffic would need its own tuning and a delayed-label feedback loop.
