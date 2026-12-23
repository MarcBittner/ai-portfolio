# member-safety-enforcement-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://member-safety-enforcement-desk-demo.tanglement.dev

![review queue with a child safety case open](docs/screenshot.png)

A safety team for an online chess community has two ways to fail: harm slips through, or a genuine player is restricted by mistake. This desk puts both in front of the reviewer. It ranks reports and flags, says why each one was flagged, lets the right role act, and can undo any action. All members, messages and past cases are invented.

## Try it

1. Press **Reset sample data**. **Child safety #101** is open first, scored 95%, with the reasons listed. Messaging is already held, waiting for a person.
2. Under **Decision**, set **Action** to *Close account*, fill **Reason for the next reviewer** and press **Record decision**. As a support agent you are refused. Set **You are signed in as** to *Safety lead* and press **Record decision** again, then **Draft notice to member**.
3. Open **Harassment #102**, choose *Mute chat for 24 hours*, give a reason and press **Record decision**. The chat rows under **What blitz_ollie can do now** turn off. Fill **Reason for reversing**, press **Reverse**, and they return.
4. Press **Threshold check**. At 45% two genuine players are restricted by mistake. Drag the slider to 80% and see what is missed instead.
5. Press **Audit log** to read every step and whether the log still verifies.

## Why it is built this way

- The system may only take reversible actions by itself, and a person confirms them. Closing an account always takes a safety lead.
- Permissions are worked out on the server from age, age check, trust level and active actions. Web, iOS and Android would ask the same question and get the same answer, and reversing an action restores it exactly.
- Every score comes with the signals behind it, so a reviewer can disagree with a reason, not just a number. The scorer is a transparent set of rules standing where a trained model would.
- A language model only words the notice to the member. Code rejects a draft that drops the decision or the appeal, or names another member, and then shows a fixed template and says so.

## Technical details

- PHP 8.3 and Symfony 7 API, SQLite with parameterised SQL. Decisions run under a write lock, so one case cannot be decided twice.
- The audit log is append-only in the application, and each entry holds the hash of the one before it.
- React 18 and TypeScript, built with Vite.
- Tests: PHPUnit drives the HTTP API (roles, reversal, deletion holds, age checks, log tampering, threshold trade-off), PHPStan level 6, Vitest and a type check for the web code. All run in CI.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: real sign-in (the role picker stands in for it), a trained classifier, an event stream between services, mobile apps, a real age-check provider. Deletion shows the plan and records the request; it does not erase data. Visitors share one database.

```sh
docker build -t member-safety-enforcement-desk . && docker run -p 8080:8080 member-safety-enforcement-desk
```
