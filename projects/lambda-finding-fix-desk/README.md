# Lambda finding fix desk

![Findings on Python Lambdas ranked with service context, with the attack replayed against the fix](docs/screenshot.png)

An application security engineer gets more findings than engineering can fix, from code scanning, code review and the yearly penetration test. This desk merges them, ranks them by what each Python Lambda really exposes (who can reach it, what data it touches, how wide its IAM role is), shows the defect next to the fix, proves the fix by replaying the attack, writes the note to the team that owns it, and turns each defect class into a required pull-request check.

**Live:** https://lambda-finding-fix-desk.demo.tanglement.ai · all data is invented and nothing touches a real system.

## Try it (about three minutes)

1. **Look at the queue.** Eight reports are six findings. A "medium" that lets one user read another's receipt is near the top. The scanner's only "critical" is last, because no outside input reaches it.
2. **Click a finding, then Replay the attack.** The old code leaks. The fixed code blocks the attack and still serves the normal request.
3. **Write the note to the engineer.** A model writes it and code checks it. **Show a bad draft being caught** shows a false all-clear being refused.
4. **Run the required check** on the sample handler at the bottom. The merge is blocked on two lines. Fix them and run it again.

## Why it is built this way

- **Code decides, the model writes.** Priority, the replay result and the merge check are plain tested code. The model only words the note, and a draft that does not name the function, invents a number or says the problem is gone is thrown away.
- **A fix is verified, not claimed.** "Verified" means the attack worked before, fails after, and the normal request still works.
- **Fix the class, not the ticket.** Each defect class has a rule that fails the next pull request that brings it back.

What it does not do: it does not read your repositories or call AWS (S3, DynamoDB and the logs are in-memory stand-ins), and its six rules are narrow patterns for this sample code, not a replacement for a scanner.

## Technical details

- Python, FastAPI, one static page. `src/findfix/handlers.py` holds each handler as reported and as fixed; `engine.py` scores and replays; `guard.py` is the AST check (it parses pasted code and never runs it).
- Score = reported severity + exposure + data sensitivity + wildcard IAM + pentest reproduction. P1 70 and up (fix in 7 days), P2 45 and up (30 days), else P3 (90 days). Every part is shown on screen.
- The model is reached through a shared gateway (`LLM_GATEWAY_URL`). The page names the tier that answered; with no model it shows a template.

```bash
cd projects/lambda-finding-fix-desk
pip install -e ".[dev]"
pytest -q && ruff check src tests
PYTHONPATH=src uvicorn findfix.api:app --port 8080
```
