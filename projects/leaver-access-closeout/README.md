# leaver-access-closeout

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://leaver-access-closeout-demo.tanglement.dev

![main screen](docs/screenshot.png)

An employee has left and their single sign-on is off. That does not mean their access is gone: apps with their own passwords, access tokens and shared passwords still work. This demo is the offboarding ticket for the person who has to close every one of those and show an auditor the proof. The employee, apps and records are invented.

## Try it

1. Press **Run offboarding**. Five accounts turn to **Verified removed**. **Social publishing** shows **Needs new owner** and **Cloud console** shows **Timed out**.
2. In the **Social publishing** row, keep **E-1007, Content lead** and press **Transfer and remove**. Ownership moves first, then the account is removed and read back.
3. In the **Cloud console** row, press **Retry and read back**. The account is read again, removed and verified.
4. Press **Rotate 3 shared secrets**. The headline changes to **Access closed out. Ready to close the ticket.**
5. Press **Close ticket**. Two follow-ups with due dates appear: the laptop not yet returned, and a token used after the last day. **Download evidence CSV** gives the record of each step.

Also try **Close ticket** before step 2: it is refused and lists every item still open. **Reset sample data** starts over.

## Why it is built this way

- An account counts as removed only when a second read of the app shows no login, session or token. An "OK" answer is not proof. On the code host, the read finds a token that outlived the member, and it is revoked.
- A timeout means "unknown", not "done". Unknown blocks the close, and a retry reads the account before it changes it.
- The only owner of an account cannot be removed until a current employee takes it over, so brand accounts are not orphaned.
- Shared secrets can be rotated only after the vault account is gone. Otherwise the person could read the new values.

## Technical details

- Python 3.11 and FastAPI. One plain HTML page, no build step. One Docker image.
- `engine.py` holds the rules. `apps.py` holds stand-in apps with their own state. `api.py` is a thin JSON layer (`/docs` lists it).
- A refused step answers 409 or 422. A timed out app answers 424.
- State is in memory: visitors share one ticket, and a restart or **Reset sample data** restores it.
- Tests (pytest) cover the read-back rule, the leftover token, the sole owner, the timeout and retry, the rotation order, the blocked close, the follow-ups and the API path.
- Not included: real connectors to any product, sign-in, more than one ticket, stored history, onboarding. No language model is used.

```sh
docker build -t leaver-access-closeout . && docker run -p 8080:8080 leaver-access-closeout
```
