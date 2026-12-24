# Sign-in rule change gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://conditional-access-change-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

A clinic network wants stricter sign-in rules. One wrong rule can stop nurses at a shared
workstation, halt a lab results job overnight, or lock out the administrators. This tool shows who
would be refused, and does not switch the rule on while that list has people or jobs on it.

**Live demo: [conditional-access-change-gate.demo.tanglement.ai](https://conditional-access-change-gate.demo.tanglement.ai)**

The clinic network and its accounts are invented.

![A blocked rule, with the accounts it would refuse](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/conditional-access-change-gate/docs/main.webp)

## Try it

1. Press **Reset demo data**. The page opens on **Require a compliant device for all staff** and reads **BLOCKED**, with 17 accounts and the reason for each.
2. Tick **Emergency access accounts** and **Unattended service accounts**. 13 clinic and outreach accounts would still be refused. Set **Rollout ring** to **Pilot: IT engineers only** and it reads **SAFE TO ENFORCE**.
3. Press **Approve and enforce**. It is refused, because the rule has not run in report-only. Press **Run in report-only**, then **Approve and enforce** again. Open **Terraform and Microsoft Graph request for this step** to see the rule as code.
4. Open **Privileged access**. Choose **eng02** as **Engineer** and **Global Administrator** as **Role**, and press **Request and approve**: refused, because eng02 is also the approver. Set **Approver** to **eng01** and press it again. **Advance clock 4 hours** removes the role.
5. Open **Joiners and leavers** and press **Run automation**. The leaver's sign-in is disabled, then one call fails and an alert names what is left. Press it again to finish.

## Screens

| Screen | What it does |
|---|---|
| Policy change | Tests one of three rules against the accounts it covers, then rolls it out in two steps |
| Privileged access | Gives an engineer a role for a few hours, and lists permanent admin rights |
| Joiners and leavers | Runs the account changes for one new, one moving and one leaving person |
| Audit evidence | Shows decisions and refusals in order, checks their chain, and offers a download |

## Why it is built this way

- **A rule that would refuse an account is not enforced.** The gate compares it with how each account usually signs in, and one refused person or job is enough to block it. It knows one usual sign-in per account, so an unusual one on a new device is not foreseen.
- **An unknown device counts as not compliant.** A gap in the records blocks the device rule instead of passing it. The other two rules do not look at devices.
- **Enforcement follows a report-only run of the same rule.** Changing the ring or an exclusion makes it a new rule that must run again. A second name must approve. On the page the first name is fixed as eng01 and the approver is picked from a list, and the server verifies neither.
- **A leaver is locked out before the group cleanup.** Sign-in is disabled and sessions are ended first, so the failed call in the demo leaves only group names behind. That failure is planted at the third call. If the first call failed, the account would still be open.

![A leaver whose sign-in is disabled while one call waits to be repeated](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/conditional-access-change-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  A --> W[What-if check]
  W --> D[Invented accounts]
  A --> S[Rollout, roles and account runs]
  S --> W
  S --> L[Hash-chained log in memory]
  W --> G[Gate verdict]
  S --> R[Terraform and Graph request as text]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | HTML, CSS and plain JavaScript |
| Rules as code | Terraform with the `azuread` provider |
| Data | Python objects in memory, no database |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/conditional-access-change-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
uvicorn access_gate.app:app --port 8080   # http://localhost:8080
```

## Technical details

- **Rules as code:** `src/access_gate/policy.py` writes each rule as Terraform and as a Microsoft Graph request. `terraform/policies.tf` holds the three rules in report-only state, and a test fails if the text of one of them is missing or changed. Text added around the rules is not noticed.
- **Roles:** each role has its own longest time, from 2 to 8 hours. A request needs a listed engineer, a different listed approver and a reason of at least 10 characters.
- **Log:** each entry carries the hash of the one before it, so an edited entry is reported. Rewriting the full chain is not detected.
- **Privacy:** the Graph calls are shown and not sent. Visitors share one state, which resets on restart.
- **Tests:** the gate, exclusions, report-only and approval, role expiry, the failed call and its repeat, an edited log, and the committed Terraform.
- **Not included:** a link to a real directory, sign-in to this tool, and saved data.
