# finding-replay-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://finding-replay-desk-demo.tanglement.dev

![triage queue with a replayed SQL injection](docs/screenshot.png)

A security engineer gets the same flaw from a code scanner, a vulnerability scanner and a bug bounty researcher, mixed in with noise. This desk merges those reports for one pull request on an event registration service, runs each code attack to see whether it works (the dependency finding is checked by which function is called), shows the developer the fix, and holds the merge until the attacks fail. All data is invented.

## Try it

1. Open the page. The **CI security check** reads **merge blocked**, and the **Triage queue** shows 8 reports merged into 6 findings.
2. Click **SQL injection in attendee search**. Under **Replay**, the search text returns a registrant from another event.
3. Press **Apply fix and replay**. The verdict changes to **fixed** and the same search returns nothing.
4. Press **Draft Jira ticket** for the ticket text, priority and due date. Nothing is sent.
5. Press **Apply all fixes**. The check reads **passed**. **Reset** starts over.

## Why it is built this way

- A finding is **confirmed** only when the attack works against the code shown. A scanner's severity alone does not block a merge.
- A fix passes only if the attack fails and the normal request still works, so deleting the feature does not count.
- The MD5 and dependency findings are kept and marked down with a reason, not hidden.
- One flaw reported by three tools is one row and one ticket.

## Technical details

- Python 3.11 and FastAPI, with one static page. API docs at `/docs`.
- The vulnerable and fixed handlers are real functions in `target.py`, run against an in-memory SQLite database and an in-memory file table. The page shows their source.
- The log search and the ticket draft are plain rules.
- Tests: pytest covers each attack before and after its fix, report merging, the merge gate, log search and tickets. CI runs them with ruff.
- Not included: the scanner, bounty, dependency and log inputs are invented samples in `data.py`. Nothing connects to SonarQube, Tenable or Jira. No sign-in.

```sh
docker build -t finding-replay-desk . && docker run -p 8080:8080 finding-replay-desk
```
