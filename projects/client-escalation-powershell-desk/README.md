# client-escalation-powershell-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://client-escalation-powershell-desk-demo.tanglement.dev

![a diagnosed escalation with four failed checks and the proposed change](docs/screenshot.png)

A senior engineer at an IT services firm gets the tickets that others could not solve, across many client companies. This desk shows four of them: missing wire emails, a blocked iPhone, a missing team drive and laptops that lose the network. For each one it checks the evidence, applies an approved change, proves the fault is gone and writes the knowledge article. All firms, people and data are invented.

## Try it

1. Press **Reset sample data**, then pick **ESC-4183** in the **Escalation queue**. Read **Already tried**.
2. Press **Run read-only checks**. Four rows read **FAIL**: the mail did arrive, and a mailbox rule sent it outside the firm.
3. Tick **Client has approved this change** and press **Apply in sandbox and re-check**. The table **Checks after the change** reads **PASS** on every row.
4. Edit **Root cause** if you like and press **Close ticket and draft wiki article**. The article includes the checks, the change and a note for the engineer who escalated.
5. Open **ESC-4186** and run the checks. The password is fine: a compliance policy asks for an iOS version that no phone has.

## Why it is built this way

- The checks and the changes are PowerShell scripts, shown on screen. An engineer can read what will run before approving it.
- Nothing changes until the read-only checks have run and the client approval is ticked. Client environments are not places to guess.
- A ticket cannot close until the same checks pass after the change. "It seems fixed" is not enough.
- The article is assembled by code from the recorded results, so it cannot claim a check that did not run.

## Technical details

- PowerShell 7 for diagnostics and changes, in `src/escalation_desk/ps/`. One long-running `pwsh` process answers requests from a Python 3.11 FastAPI service. The screen is one HTML page.
- The scripts call stand-ins named after Microsoft cmdlets (Microsoft Graph, Exchange Online, Active Directory, DHCP Server) in `Sandbox.psm1`. They read an invented snapshot. They do not connect to any tenant and their parameters are a simplified subset.
- Each browser gets its own copy of the data, held in memory. A restart clears it.
- Tests (pytest, run in CI) take every ticket through failing checks, the change, passing checks and close, and cover the refusals.
- Not included: sign-in, a real tenant connection, a ticketing system integration, firewall and virtualisation cases.

```sh
docker build -t escalation-desk . && docker run -p 8080:8080 escalation-desk
```
