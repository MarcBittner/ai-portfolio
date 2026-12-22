# verified-it-automation

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://verified-it-automation-demo.tanglement.dev

![an offboarding run where Slack said OK without doing it and a laptop could not be locked](docs/screenshot.png)

One person looks after IT for a company of 300 spread across time zones. People join, leave, change role and ask for things at all hours, and a system that answers "OK" has not always done what it was asked. This demo plans each request from the HR record, carries it out, then reads every system back before calling it done, and hands over to a person with the details when it cannot. The company, the people and the data are invented, and the systems it changes are simulated.

## Try it

1. Under **Break something**, tick **Slack answers OK to the next change but does not make it** and **Device manager cannot reach laptops**.
2. Under **Incoming requests**, press **Run** next to **Leaving today: Tomas Reyes**. The Slack step shows the false OK caught on the first try and fixed on the second. The laptop lock fails three times and the run says **needs a person**, with what is done and what is not.
3. Untick **Device manager cannot reach laptops**, then press **Resume**. Only the laptop step runs again and the run reads **verified complete**.
4. Press **Run** next to **Role change: Priya Raman**. Old access is removed at once. The production role waits: choose **Ada Mwangi** and press **Approve**.
5. In **Access check**, press **Fix** next to **Rosa Lima**, who left but still has Slack and a paid licence. Then follow **Audit evidence for this run (JSON)**.

## Why it is built this way

- Onboarding, offboarding and role changes are one operation: the difference between what HR says and what each system holds. A new case needs no new script, and the access check uses the same comparison.
- A step counts only when the system is read back and shows the change. The vendor's reply is logged but not trusted.
- A language model reads what an employee typed and picks from four known request types. Code decides what happens: it rejects apps the message never named, and admin or production access from chat is always refused.
- Removing access never waits. Granting production access or resetting an authenticator needs a manager who is not the person asking.

## Technical details

- Python 3.11 and FastAPI (API docs at `/docs`), with a small page in plain JavaScript.
- `engine.py` holds planning, approvals, retries, resume and a hash-chained audit log; `intake.py` reads requests; `company.py` is the invented HR record and systems.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when the model fails, keyword rules read the request and the screen says so.
- Tests (pytest) cover read-back, retries, resume without repeating work, approval rules, seat recovery, model override and audit tampering.
- Not included: real Rippling, Google Workspace, Slack, AWS or device management calls, sign-in, and storage. State is in memory, shared by all visitors, and resets on restart. The minutes saved figure assumes 4 minutes per change.

```sh
docker build -t verified-it-automation . && docker run -p 8080:8080 verified-it-automation
```
