# Landing Zone Move Rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://landing-zone-move-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A cloud architect moves AWS accounts from an old layout into the target landing zone. Each move swaps
security rules the account inherits, and a rule nobody thought of can stop a live service. This app replays the
account's logged calls against the new rules and says what would stop.

**Live demo: [landing-zone-move-rehearsal-demo.tanglement.dev](https://landing-zone-move-rehearsal-demo.tanglement.dev)**

The organization, its accounts and its logs are invented.

![Six accounts that change OU, and the calls that would stop in the selected one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/landing-zone-move-rehearsal/docs/screenshot.png)

## Try it

1. The page opens on **permits-portal-prod**, marked **Do not move**. Four calls in us-east-1 would stop, because the target allows only two other regions. Press **Draft an exception**, read the six checks and press **Use this exception**. The account now reads **May move**.
2. Open **data-exchange-prod**, marked **Cannot tell yet**. Type `network-change` as the value of `aws:PrincipalTag/duty` and press **Use this value**. One question is left: S3 data events were off.
3. Press **Load data events**, **Fill in an example record**, then **Add these records**. The client uses TLS 1.1. The account now reads **Do not move**.
4. Open **identity-bridge-prod**. Its rule allows no exceptions, so press **Hold back until it changes**.
5. Press **Write the change plan**. You get one policy update and two moves in a safe order, the accounts left out and why, and a script with an undo for each step.

## What it does

| Part | What it does |
|---|---|
| This wave | Each account with its route, verdict and reason |
| Destination | Pick another OU and the verdict is worked out again |
| Calls that would stop | The rule, the level it is attached to, and the CloudTrail record behind each logged call |
| Standard guardrails | Up to eight forbidden attempts, tried before and after the move |
| What it inherits | The policies on the path today and after. Press one to edit |
| Load your own | CloudTrail files or pasted records, and your own organization file. |
| Change plan | Ordered steps, each replayed, as a shell script |

## Why it is built this way

- **Unknown is an answer.** CloudTrail does not record some things a rule asks about, such as a role's tags. A new unknown keeps the account from moving until someone supplies the value or signs for it.
- **It checks both directions.** A move can break a call, and it can also drop a guardrail. **analytics-lab** would lose one, and the app looks for a policy that closes the gap. It tries only the guardrails in the organization file.
- **Exceptions are narrow and end by themselves.** A draft names one role, the actions that would stop, the region and an end date inside the policy. It is refused if another role could use it, if it opens a guardrail, or if it stops a call in another account. Where a rule denies a wildcard such as `s3:*`, the role is let off the whole rule, and the draft says so.
- **Logs miss rare days.** Steps of a recovery plan are replayed too, if the organization file lists them. **case-records-prod** would fail only on the day of a disaster, so no log shows it.
- **The plan is tested step by step.** The whole organization is replayed after every step, because a policy update reaches accounts that are not moving. It is a replay, not a test in AWS.

![The change plan: three steps, each replayed, the accounts left out, and the script](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/landing-zone-move-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  S[FastAPI] -->|static files only| B[Browser tab]
  L[CloudTrail records] --> T[Record parser] --> E
  O[Organization file] --> E[Policy evaluator]
  E --> R[Rehearsal: before and after]
  R --> X[Exception drafts and checks] --> R
  R --> P[Change plan and script]
```

## Stack

| Layer | Choice |
|---|---|
| Page and logic | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, `/health` |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker.

```bash
docker build -t landing-zone-move-rehearsal .
docker run -p 8080:8080 landing-zone-move-rehearsal
# then open http://localhost:8080
```

## Technical details

- **Privacy:** the server has no route that accepts data, and its content security policy tells the browser to refuse connections from the page. A reload clears your data.
- **Policy rules covered:** Allow at every level, Deny at any level, NotAction, NotResource, wildcards, and string, ARN, number, date, Boolean, IPv4 and Null conditions. Policy variables count as unknown. The management account and service-linked roles are exempt.
- **Limits checked:** 10 policies per root, OU or account, and 10,240 characters per policy.
- **Log limits:** a call that is in neither the log nor a recovery plan cannot be found. CloudTrail has no event for PassRole. Specific API Gateway rules read as unknown. Missing data events are asked about only if the log shows other calls to that service. Questions today's rules already leave open are not raised. Files may be up to 40 MB unpacked.
- **Tests:** expected results for operators, policy paths and the rewritten exception were worked out by hand.
- **Not included:** Azure management groups, resource control policies, identity policies, a live AWS connection. The app writes the script and does not run it.
