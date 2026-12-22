# identity-lifecycle-runbook-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://identity-lifecycle-runbook-desk-demo.tanglement.dev

![work queue with a leaver's plan and PowerShell runbook](docs/screenshot.png)

For the team that looks after sign-in and cloud access in a large organisation. People join, change jobs and leave, and their access often does not follow. This desk compares HR records with Microsoft Entra ID and AWS IAM Identity Center, lists every gap, and turns each one into an ordered plan and a PowerShell runbook. All the data is invented.

## Try it
1. The first leaver, **Hana Orlov**, is already open. Read the six steps under **Plan** and the **PowerShell runbook** below them. Press **Run plan (simulated)**: she leaves the queue and the **Audit trail** records it.
2. Press the **Joiners without access** tile and click **Lena Aalto**. Press **Run plan (simulated)**: it is refused, because the plan grants privileged access. Choose a name under **Approver** and press the button again.
3. Press the **Unused admin access** tile. The first person holds an administrator permission set not used for over 90 days. The plan removes only that.
4. Press **App sign-in checks** to see which federated applications lack MFA, have a certificate about to expire or allow unsafe redirects.
5. Press **Reset sample data** to start over.

## Why it is built this way
- Written rules decide every step from the HR record and a role table, so the same input always gives the same plan and a reviewer can read why.
- Removals run before grants, so someone changing jobs never holds both sets of access at once.
- A leaver's account is disabled and their sessions revoked first, because removing groups does not end a session that is already open.
- Granting a privileged permission set needs a second person. The API enforces this, not only the screen.

## Technical details
- Python 3.11 and FastAPI, with a plain HTML and JavaScript front end. API reference at `/docs`.
- The planner is written as an AWS Lambda handler that takes one identity as JSON. The web app calls it directly; it is not deployed to Lambda.
- The runbook uses Microsoft Graph PowerShell and AWS.Tools cmdlets. It is generated as text and has not been run against a real tenant.
- 2,400 identities are generated with a fixed seed and held in memory.
- Tests (pytest) cover each kind of change, repeat runs, step order, the approval rule, quoting in the runbook and the application checks.
- Not included: sign-in to the desk itself, real Entra ID or AWS connections, Logic Apps or Power Automate flows, storage.

```sh
docker build -t idlife . && docker run -p 8080:8080 idlife
```
