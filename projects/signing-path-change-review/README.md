# Signing path change review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://signing-path-change-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security engineers review small permission changes all week. Each can look harmless and still let one person
move money alone. This app reads a change, works out every new way to sign with the key that mints money, and says
whether anyone would be alerted.

**Live demo: [signing-path-change-review-demo.tanglement.dev](https://signing-path-change-review-demo.tanglement.dev)**

All people, accounts and logs are invented.

![A blocked change with the route from an engineer to the signing key](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signing-path-change-review/docs/screenshot.png)

## Try it

1. The page opens on **Recon job**. The verdict is **Block**: three identities could sign alone. Press the first step
   of the route to see the role binding that grants it and the audit log event it writes.
2. Press **Pin the trust back to the signer**, the obvious fix. It still says **Block**, because an engineer can
   create a job that runs as the signer. It also stops the recon job reading the public key.
3. Press **Move the job to its own namespace**. The verdict turns to **Approve** and both things the change is for
   still work.
4. Open **Quiet an alert**. It grants nothing, yet it is blocked: it silences a rule on a route that is open today.
   Press **Page unless a drill was approved** to stop the noise and keep the alert.
5. Open **Your change**, paste this into **Proposed change** and press **Review change**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata: { name: quick-fix, namespace: treasury }
roleRef: { kind: ClusterRole, name: edit }
subjects: [{ kind: Group, name: data-eng }]
```

## What it does

| Part | What it does |
|---|---|
| Verdict | **Block**, **Needs a person** or **Approve**, with the reason |
| Route | Each step from a person or a stolen pod token to a signature, with its grant and log event |
| Fix panel | Sample fixes, checked against what the change is for. **Leave one resource out of the change** works for any change |
| Would anyone notice? | Candidate alert rules, replayed against the route and a week of logs. **Add rule** puts one in force |
| Review comment | The findings as text for the pull request. **Copy review comment** |
| Editor | Your own change and estate, typed, pasted or uploaded |

Other samples: **CI branches**, **Skip review** and **Ledger exports**, which is harmless and approved.

## Why it is built this way

- **Grants are followed as a chain.** The search joins GitHub review rules, Argo CD projects, Kubernetes roles, IAM
  trust policies and the KMS key policy.
- **A change cannot vouch for itself.** Who signs, what must keep working and which keys guard funds are taken from
  the estate before the change.
- **What it cannot read stops an approval.** An unknown resource type, a `NotAction` statement or a grant to an
  unknown group gives **Needs a person**. An unknown condition never narrows an allow or enforces a deny.
- **A fix has to keep the purpose.** Closing a route by breaking the job is reported as broken, not as fixed.
- **Quiet rules are shown as quiet.** A rule that excludes the signer role does not see an attacker who has become
  the signer. The step says so, and candidate rules are counted for noise before they can be added.

![A step of the route with its grant and log event](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signing-path-change-review/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  I[Estate and change: YAML or JSON] --> P[input.ts]
  P --> M[model.ts]
  M --> G[graph.ts: route search]
  L[One week of logs] --> D[detect.ts: rules]
  G --> R[review.ts: verdict]
  D --> R
  R --> U[React page]
  S[FastAPI] -->|serves the built files| U
```

## Stack

| Layer | Choice |
|---|---|
| Review engine | TypeScript, js-yaml, runs in the browser |
| Page | React 18, built with Vite |
| Server | Python 3.11, FastAPI, uvicorn |
| Tests | Vitest for the engine, pytest for the server |

## Run it

Needs Node 22 and Python 3.11.

```bash
(cd web && npm ci && npm test && npm run build)
pip install -e ".[dev]" && pytest -q
python -m uvicorn signingpath.main:app --port 8080
```

Or `docker build -t signing-review . && docker run -p 8080:8080 signing-review`.

## Technical details

- **Privacy:** the review runs in the browser. A content policy stops the page sending anything,
  and nothing is stored.
- **Input:** Kubernetes YAML, `pulumi preview --json`, a Pulumi stack export, or the short forms shown in the editor,
  up to 300,000 characters. Pulumi resource names must match between estate and change.
- **Followed:** IAM role trust and role policies, KMS key policies, pod creation, exec and service account tokens,
  GitHub review rules, GitHub and cluster web identities, and automated Argo CD sync.
- **Not followed:** service control policies, permission boundaries, IAM users' own policies, existing KMS grants,
  cluster access mappings, Argo CD manual sync, code owners, the network edge and on-chain controls.
- **Limits:** one shortest new route is shown per identity. The approval rule pairs signatures with approvals by
  time, not by message, so it shows that the count is off, not which signature is wrong. There is no sign-in.
- **Data:** one account, one key and a generated week of logs. No language model is used.
- **Tests:** hand-traced routes, every sample and fix, attempts to slip past, and malformed input.
