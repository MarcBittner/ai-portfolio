# Cross-cloud path preflight

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cross-cloud-path-preflight-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A Terraform plan says what it will add and change. It does not say that the phone system will lose the claims system. This tool reads the plan for Azure and AWS, follows each connection on your list there and back, and says what to change before you apply.

**Live demo: [cross-cloud-path-preflight-demo.tanglement.dev](https://cross-cloud-path-preflight-demo.tanglement.dev)**

The company, networks and addresses are invented. The sample plan is a real one, made by Terraform with both providers.

![The verdict on the sample plan, the paths it hits and three ways forward](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-cloud-path-preflight/docs/screenshot.png)

## Try it

1. The page opens on **Do not apply this plan**. Below, **Eligibility lookup during a call** is open: the request arrives, but the reply to one of two zones turns into the acquired office.
2. Press **Show the repair**. You get four edits as Terraform lines, two of them with another edit that would do as well.
3. Press **Use these edits**. The headline changes to **No path on your list stands in the way**, for all 12 paths.
4. Under **Connections that change and are not on your list**, press **Must be closed** on the first row. An old firewall rule lets the office servers in, so the repair needs one more edit.
5. Press **Make the change record**. You get the paths, the code edits and a test command for each path.

## What it does

| Part | What it does |
|---|---|
| Three ways forward | Counts the right paths if you apply as it is, hold some changes back, or repair first |
| Paths on your list | Shows each path today and after the plan, hop by hop, with the resource that decides |
| Connections that change and are not on your list | Compares pairs of subnets on four ports |
| What the plan changes | Holds a change back or edits its values, then checks again |
| Use your own plan | Reads the output of `terraform show -json` |

## Why it is built this way

- **The reply is followed too.** A connection counts as open when the request arrives and the reply comes back through the same firewalls. The limit: one TCP port at a time, IPv4 only.
- **A group of addresses is split where a rule splits it.** If a route takes half of a subnet, the path fails for that half and the page says so. The limit: 192 address pairs for each start, then it answers "Cannot tell".
- **A repair is tried before it is shown.** Edits come from the hop that failed. The check then runs again on your whole list, and the shortest set that passes is shown. The limit: it knows a fixed set of edits and searches for about four seconds.
- **A gap is called a gap.** A route into something the check does not read, or a missing route where BGP may bring one, gives "Cannot tell". The limit: a learned route that overrides one in the plan stays unseen.
- **Secrets stay in the browser.** The page drops each attribute that is not on a fixed list before it sends your plan. The limit: names, addresses and rules are sent.

![The four edits of the repair, as Terraform lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-cloud-path-preflight/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Terraform plan as JSON] --> S[strip.ts: drop what is not read]
  S --> A[FastAPI]
  A --> L[plan.py: today and after]
  L --> N[network.py: walk one packet]
  N --> C[check.py: verdict per path]
  C --> R[repair.py: propose, then check again]
  R --> C
  C --> D[report.py: three ways, change record]
```

## Stack

| Layer | Choice |
|---|---|
| Input | Terraform plans for the Azure and AWS providers |
| Check | Python 3.11, standard library |
| API | FastAPI, Uvicorn |
| Page | React 18, TypeScript, Vite |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/cross-cloud-path-preflight
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest
python -m uvicorn pathcheck.main:app --app-dir src --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** a plan is checked in memory and not stored. A network plan is still sensitive, and in health care the networks carry protected records, so run your own copy for real ones.
- **Limits:** up to 60 paths and 4 MB per check.
- **Not followed:** ExpressRoute, Virtual WAN, AWS VPN gateways, load balancer rules, security groups on single Azure network cards. The page lists those it finds.
- **Data:** `terraform/` holds the code of the sample. `scripts/make_sample_plan.py` makes the plan without a cloud account.
- **Tests:** the sample was worked out by hand first. `tests/test_rules.py` holds one small network per routing or filter rule.
- **Assumption:** a private endpoint answers to the router that asked it, which then routes the reply.
- **Left out:** sign-in, pipeline integration, Bicep and CloudFormation input.
- **Main choice:** working from the plan instead of testing the live network. A live test is surer, but comes too late.
- **At ten times the size:** the subnet comparison needs a worker. Today it stops after three seconds and says so.
