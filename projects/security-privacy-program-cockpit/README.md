# Security and privacy program cockpit

One screen set a security and privacy leader runs the whole program from: which controls are really operating, which risks are above appetite, which data subject requests are about to miss their legal deadline, which processing activities have no impact assessment, which vendors and AI tools are unsafe to approve, and what the board should be told.

Live demo: https://security-privacy-program-cockpit.demo.tanglement.ai

Everything is synthetic: a fictional remote-first brokerage with thousands of independent agents in the US, Canada and Europe. The control mappings and deadlines are short paraphrases made for the demo, not legal advice and not an official crosswalk.

## Try it (about 3 minutes)

1. **Board.** Overall posture, posture by NIST CSF function, the risks above appetite, overdue privacy requests and the critical vendors. Every number is computed from the tabs behind it.
2. **Risk register.** Open K5 (a vendor or AI tool holds agent personal data without a DPA). Try to accept it as a named executive for 200 days: refused, acceptances are capped at 180 days. Accept it for 90 days and go back to the Board: the count of risks needing a decision falls by one. A risk already within appetite cannot be "accepted" at all.
3. **Privacy requests.** The clocks differ by law (CCPA/CPRA 45 days, GDPR and PIPEDA 30, other US states 45). Two requests are overdue. Extend DS-1046 with a reason: its deadline moves by the extension the law allows. Try to extend an overdue request: refused, an extension has to be made before the deadline, once.
4. **Data map.** Three activities process personal data with no impact assessment, hold records past the retention policy and move non-US data to the US with no transfer mechanism. Schedule an assessment with an owner and a date.
5. **Vendors and AI tools.** The AI call notetaker has no DPA, no SOC 2 report and trains on customer data. Approving it outright is refused; approve it with written conditions or reject it.
6. **Breach clock.** Pick a scenario. Each jurisdiction's notification deadline is counted from discovery, with hours left.
7. **Board again.** Press **Draft summary with model**. The language model writes two sentences from five computed figures; code accepts the text only if every number is in the facts and every fact is stated. Then open the memo and the **Audit** tab: every decision above is a hash-chained entry.

## Why it is built this way

- A control counts in full only when it is operating and its evidence is under 180 days old. A policy that exists but is not proven operating counts 40%, a stale control 50%, a gap 0. The posture score therefore moves when evidence is refreshed, not when someone edits a spreadsheet.
- Residual risk is derived from the linked controls, so closing a control gap visibly reduces the risk it covers.
- The model never decides anything. It only phrases the board summary, and its output is rejected if it adds a figure or drops a fact. Without a gateway the memo simply has no model paragraph.
- Each visitor gets an isolated workspace, so decisions are not shared between people trying it.

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step. State is in memory per workspace (60 kept).
- `src/spp/seed.py` holds the synthetic data (25 controls mapped to NIST CSF, ISO 27001:2022 and SOC 2; 10 risks; 14 requests; 8 processing activities; 8 vendors; 3 breach scenarios) and a fixed "as of" date so results are repeatable.
- `src/spp/engine.py` holds all rules: control effectiveness, residual risk, request deadlines and extensions, data-map findings, vendor tiering, breach clocks, the hash-chained audit log and the board-summary check.
- `src/spp/gateway.py` calls the shared LLM gateway (`LLM_GATEWAY_URL`) and reports which tier answered.
- Tests: `pytest -q` (engine rules, HTTP flows, summary check, audit tamper detection); lint: `ruff check src tests`.
- Docker image listens on `$PORT` with `GET /health`; Oracle limits are in `oracle.conf`.
