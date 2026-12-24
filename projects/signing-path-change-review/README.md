# Signing path change review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://signing-path-change-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small permission change can look harmless and still let one person move money alone. For security engineers, this app
reads a change, looks for new ways to sign with the key that mints money, and says if an alert would fire.

**Live demo: [signing-path-change-review-demo.tanglement.dev](https://signing-path-change-review-demo.tanglement.dev)**

All people, accounts and logs are invented.

![A blocked change with the route from an engineer to the signing key](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signing-path-change-review/docs/screenshot.png)

## Try it

1. The page opens on **Recon job**. The verdict is **Block**: 3 identities could sign alone. Press the first step
   of the route to see what grants it and what it writes to the log.
2. Press **Pin the trust back to the signer**. Still **Block**, because an engineer can
   create a job that runs as the signer. The job also loses the public key.
3. Press **Move the job to its own namespace**. The verdict turns to **Approve** and both things the change is for
   still work.
4. Open **CI branches** and press **Add a push-only role for branches**. Still **Block**: the role may push over the
   image the signer runs. **Push branches to their own image repository** gives **Approve**.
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
| Route | Each step from a person or a stolen service account token to a signature |
| Fix panel | Sample fixes. **Leave one resource out of the change** shows what each part opens |
| Would anyone notice? | Candidate alert rules, tried on the route and a week of logs. **Add rule** puts one in force |
| Review comment | Text for the pull request. **Copy review comment** |
| Editor | Paste or upload your own data |

Other samples: **Skip review**, **Quiet an alert** and **Ledger exports**, which is harmless and approved.

## Why it is built this way

- **Grants are followed as a chain.** The search joins GitHub review rules, Argo CD projects, Kubernetes roles, image
  repositories, IAM trust policies and the KMS key policy. Other steps are not seen.
- **A silent route is shown first.** If one way pages and another does not, you see the one that does not. Only one
  route per identity is shown.
- **A change does not set its own rules.** Who signs, what must keep working and which keys guard funds are read from
  the estate before the change. If the estate is wrong, the verdict is too.
- **An unread resource stops an approval.** An unknown resource type, a `NotAction` statement, an unknown GitHub
  repository or an estate without a funds key gives **Needs a person** at best. Unknown fields are skipped.
- **A fix has to keep the purpose.** Closing a route by breaking the job is reported as broken. For your own change, only
  what the estate lists under `RequiredAccess` is checked.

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
cd projects/signing-path-change-review/web
npm ci && npm test && npm run build
cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]" && pytest -q
python -m uvicorn signingpath.main:app --port 8080
```

Or `docker build -t signing-review .`, then `docker run -p 8080:8080 signing-review`.

## Technical details

- **Privacy:** the review runs in the browser. A content policy blocks requests from its script.
  Your text is not stored.
- **Input:** Kubernetes YAML, `pulumi preview --json`, a Pulumi stack export, or the short forms shown in the editor,
  up to 300,000 characters each. Pulumi resource names must match between estate and change.
- **Followed:** IAM role trust and role policies, KMS key policies, pod creation, shells in pods, service account
  tokens, pushes over an ECR image used by tag, GitHub review rules, GitHub and cluster web identities, and automated Argo CD sync.
- **Not followed:** service control policies, permission boundaries, IAM users' own policies, existing KMS grants,
  cluster access mappings, what a secret opens, escape from a new pod to its node, Argo CD manual sync, code owners,
  approvals gone stale after a later push, the network edge and on-chain controls.
- **Limits:** the approval rule pairs signatures with approvals by time, not by message. Huge estates are
  refused. There is no sign-in.
- **Data:** one account, one key, a generated week of logs. No language model is used.
- **Tests:** hand-traced routes, the samples, changes that must not be approved, and malformed input.
