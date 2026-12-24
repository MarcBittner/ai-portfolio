# expert-activation-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://expert-activation-desk-demo.tanglement.dev

![experts stuck between interview and project work](docs/screenshot.png)

A company that puts experts to work on AI data projects loses days when someone passes the interview and then gets stuck before starting: an identity check fails, a contract sits unsigned, a payout account is never created. This console shows the operations team who is stuck, why, which project is short of people, and the safe next action. All people and data are invented.

## Try it

1. Press **Reset sample data**, then wait ten seconds. **Stuck** lists everyone who needs a person, and each project card shows how many experts are working.
2. Press **Open** beside **Lukas Weber**. Under **Vendor records** his contract DOC-106 was requested 2 times: the first reply was lost, and the retry got the same contract back instead of a second one.
3. The payments service is down. Press **Restore service**, then **Retry all failed payouts (4)**. The four experts leave the stuck list and the project cards fill.
4. Press **Open** beside **Maria Gonzalez**. Type `Maria Gonzalez Ruiz` in **Legal name** and press **Save name and retry**. Then press **Simulate signature** to finish her activation.
5. Press **Open** beside **Amara Diallo**. Write a reason in **Reason for your decision** and press **Approve**. She moves on and stops at the contract signature.

## Why it is built this way

- Every vendor request carries a key made from the step and the expert, so a retry after a timeout cannot create a second contract or payout account.
- Workers claim due steps with `for update skip locked`, so several can run without taking the same one.
- A timeout is retried with a growing delay, three times at most. A wrong name is not retried, because only a person can fix it.
- Each expert has a version number. An action taken on a stale screen is refused.

## Technical details

- TypeScript throughout. Node 22 REST API, React 18 front end built with esbuild, PostgreSQL through `pg` with parameterised SQL.
- The workflow is in `src/workflow.ts`. The vendors (identity, e-signature, payments, workspace) are simulated there. The interview scores are sample data; no model is called.
- One Docker image that starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests run in CI against a real PostgreSQL: the lost reply, the outage and bulk retry, the name fix, review rules, stale versions and concurrent workers.
- Not included: sign-in, real vendor calls, schema migrations.

```sh
docker build -t expert-activation-desk . && docker run -p 8080:8080 expert-activation-desk
```
