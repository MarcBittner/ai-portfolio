# Who gets in with only a password?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://password-only-door-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company has bought another. From Monday the new accounts need a second sign-in step: a phone prompt or a key after the password.
The head of IT wants to know whose door stays open and who gets locked out.

**Live demo: [password-only-door-check.demo.tanglement.ai](https://password-only-door-check.demo.tanglement.ai)**

The company and its 120 accounts are made up. Nothing is connected to Microsoft. Rules decide. It uses no AI.

![Two counts for Monday and the rows that need work](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/password-only-door-check/docs/screenshot.png)

## Try it

1. Leave **Everyone on Monday** chosen and press **Check Monday**. A stolen password alone opens 93 accounts today and 34 on Monday. Outside on Monday: 17 people, 4 machines.
2. Open the row **Never set up a second step**. It lists 19 accounts, each with its export line, with the deciding rule.
3. Choose **Everyone, set-up only at a company site or with a one-time pass** and press **Check Monday**. Open accounts fall from 34 to 6. People outside rise from 17 to 26.
4. Press **Approve Monday's list**. You get dates, owners, 52.75 hours and 3849 dollars, what stays open, and the rules as a file.

## What it does

| Part | What it does |
|---|---|
| The choice | Three ways to begin, each with its cost. |
| Two counts | Open to a stolen password; outside on Monday. |
| Not known | Shown as its own count and rows. Never counted as fine. |
| Rows | At most nine causes, each with fix, owner, hours, cost and date. |
| Approval | One page of text with three dates, and the rules in report-only. |

The setup export calls 85 accounts ready. 60 of them still open with only the password today. It answers another question.

## Why it is built this way

**Two questions for each account.** "Is a stranger kept out?" and "Does the owner still get in?" have separate answers: yes, no or not known.

**Set up is not asked for, and asked for is not closed.** A registered phone protects nothing if a rule leaves the account out. An account that must have a second step but has none may be claimed by whoever signs in first. A rule on registration closes that. Report-only mode does not evaluate [rules on user actions](https://learn.microsoft.com/en-us/entra/identity/conditional-access/concept-conditional-access-report-only), yet the [page for that rule](https://learn.microsoft.com/en-us/entra/identity/conditional-access/policy-all-users-security-info-registration) says to begin in report-only.

**Rules are combined in code.** All that apply must be met. Leaving out beats putting in. Groups inside groups count.

**Checked two ways.** 40 hard accounts had their 240 answers written by hand before the checker existed; the first run matched all of them. A second program, written by a helper that never saw the checker, answered 30 made-up companies (11,034 answers).

| Fault, counted apart | First run | Last run |
|---|---|---|
| Called closed but open | 0 | 0 |
| Called fine but stopped | 0 | 0 |
| Called not known though knowable | 0 | 0 |

The helper worked from the builder's description of the rules, not Microsoft's pages. So this finds slips in the code, not misreadings of Microsoft.

![A row opened to its accounts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/password-only-door-check/docs/detail.png)

## Who runs it this way

A [2022 threat report](https://cloud.google.com/blog/topics/threat-intelligence/apt29-continues-targeting-microsoft), opened on 1 January 2027, describes a dormant account claimed by a stranger who enrolled their own second step. It advises trusted places and one-time passes for enrolment.

The rules follow Microsoft's pages, opened on 1 January 2027: [rollout](https://learn.microsoft.com/en-us/entra/identity/conditional-access/plan-conditional-access), [users and groups](https://learn.microsoft.com/en-us/entra/identity/conditional-access/concept-conditional-access-users-groups) (leaving out wins; nested groups count), [policies](https://learn.microsoft.com/en-us/entra/identity/conditional-access/concept-conditional-access-policies) (all that apply must be met), [older programs](https://learn.microsoft.com/en-us/entra/identity/conditional-access/concept-conditional-access-conditions), [one-time passes](https://learn.microsoft.com/en-us/entra/identity/authentication/howto-authentication-temporary-access-pass) (not for outside guests) and [emergency accounts](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access). Property names: [registration details](https://learn.microsoft.com/en-us/graph/api/resources/userregistrationdetails?view=graph-rest-1.0), [policy](https://learn.microsoft.com/en-us/graph/api/resources/conditionalaccesspolicy?view=graph-rest-1.0) and [sign-in](https://learn.microsoft.com/en-us/graph/api/resources/signin?view=graph-rest-1.0), also checked against `@microsoft/microsoft-graph-types` 2.43.1.

## Architecture

```mermaid
flowchart LR
  B[Browser: plain HTML and JavaScript] -->|choice| A[FastAPI app.py]
  E[Four JSON exports] --> R
  A --> R[rules.py: counts, rows, approval]
  R --> N[engine.py: two answers per account]
  R --> C[costs.py: assumed hours and prices]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, uvicorn |
| Page | Plain HTML, CSS and JavaScript, no build step |
| Data | Four JSON files in the shape of Microsoft Graph, written by `tools/make_exports.py` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn doorcheck.app:app --port 8080
```

## Technical details

- **Privacy:** nothing a visitor does is stored. The page sends only the choice and a fingerprint.
- **Limits of the rules:** device state, sign-in risk, partner agreements, older per-user settings and security defaults are not modelled. A rule about devices or risk gives "not known".
- **Limits of the data:** sign-ins cover 30 days, so quarterly jobs are not seen. The setup export can lag. The buying company's own tenant and the merge are not covered.
- **Assumption:** 65 dollars for an hour, 30 dollars for a key, in `costs.py`. Nothing is measured.
- **Assumption:** an account on five or more devices is shared, and each device is one person. A site visit on three days counts as regular.
- **Unlike Microsoft's sample rule,** guests are not left out, so nobody can claim their account from outside.
- **Left out:** system lists, licences, uploads, sign-in, a rule editor.
- **Main choice:** two answers per account. Not taken: one traffic light, which hides accounts that are set up but open.
- **At ten times the size:** work out each rule scope once per group, and page the account lists.
- **Real data:** sign-in records name people. Which data protection law applies was not checked.
- **First month:** read the four exports with read-only rights. Walk the not-known rows with site managers. Switch the rule on site by site.
