# Payments API authorization bug finder

![Attacks on each payments endpoint, before and after one shared authorization library](docs/screenshot.png)

Who can move, read or approve money that is not theirs? This takes a small payments API, replays that question against every endpoint, and fixes the whole class of bug with one shared library, shown as a diff. Then it replays the same requests against the patched code.

**Live:** https://payments-authz-fix-desk.demo.tanglement.ai · all data is invented and nothing touches a real system.

## Try it (about three minutes)

1. **Run the attacks.** Six requests that should be refused succeed, including one customer sending money from another customer's account. Two endpoints that look unprotected turn out to be fine.
2. **Click a finding.** You see the code, the request, the response before and after, and can retry it as any other caller.
3. **Show the diff.** One new library that refuses anything not listed, and handlers that get shorter. **Write the pull request description** asks a model; code checks the draft. **Show a bad draft being caught** shows one being refused.
4. **Triage a bug bounty report.** A model picks the endpoint from the report's wording. The replay decides whether the bug is real.
5. **Run the check** on the sample handler at the bottom. The merge is blocked. Rewrite it with `authkit.load` and run it again.

## Why it is built this way

- **Fix the class, not the ticket.** Six bugs of five kinds are closed by one library with a handful of functions, and a pull-request check stops new handlers from going around it.
- **A bug is proven, not guessed.** A finding means the request really succeeded. A fix means that request is now refused and the normal request still works.
- **The model never decides.** It words the description and routes a report. What is a bug, and whether it is fixed, comes from running the code.

What it does not do: it does not read your repositories. The handlers, callers and attack requests are written for this sample; on a real codebase the attack requests would have to be generated from the route and role definitions.

## Technical details

- Python, FastAPI, one static page. `src/payauthz/service/handlers_before.py` and `handlers_after.py` are both executed, and the diff on screen is computed from those files and `authkit.py`.
- `authkit`: a deny-by-default policy table, `load` (permission plus tenant check, and a missing record looks the same as another tenant's), `second_person` (two-person rule), `only` (writable fields), `public` (open on purpose).
- `guard.py` is the pull-request check. It parses the handler with `ast` and never runs it. Its three rules are narrow patterns for this code shape, not a replacement for a scanner.
- The measured comparison on the page is over eight hand-written endpoints with known answers, so it shows the method on this sample only.
- The model is reached through a shared gateway (`LLM_GATEWAY_URL`). The page names the tier that answered; with no model it uses a template and a keyword match.

```bash
cd projects/payments-authz-fix-desk
pip install -e ".[dev]"
pytest -q && ruff check src tests
PYTHONPATH=src uvicorn payauthz.api:app --port 8080
```
