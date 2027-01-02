# Someone leaves: which passwords do they still know?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://who-still-knows-the-password-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

For whoever runs IT at a small remote clinic. Someone leaves, every account is closed and read back, and one thing stays open: a shared login (one user name that a whole team uses) whose password they read months ago, before they changed teams. The vault shows no access, but they still know it.

**Live demo: [who-still-knows-the-password-demo.tanglement.dev](https://who-still-knows-the-password-demo.tanglement.dev)**

The clinic, its people, laptops, apps and figures are made up. There is no patient data.

![The leaver's accounts, with the shared login on top](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/who-still-knows-the-password/docs/screenshot.png)

## Try it

1. Press **Offboard Sofia**. The list shows **Shared login: Fax portal** as **STILL OPEN**, on top. The other accounts read **closed**. AWS and the laptop read **waiting**.
2. Under the fax portal, open **The dates and the lines they come from**. Sofia copied the password on March 12. It was set on January 20 and has not changed.
3. Under **How do we close it?**, press **Change it at 7:00 PM, when the evening shift ends**, then **Confirm this choice**. The row reads **waiting**, planned for 7:00 PM. It does not read closed.
4. Press **Download the access review (CSV)**. Each account has an owner, a decision, a note and a proof.

**Show me in 4 steps** walks the same path. **Reset sample data** starts over. Two other leavers can be picked: one still has a login open today, one ends as **cannot tell** with a question and a person to ask.

## Why it is built this way

- **Knowing is not access.** The checker joins four files: the vault's event log, each login's password history, the saved team lists of past reviews and the roster.
- **A note edit is not a new password.** Only the history date counts. "Edited groups" does not say which group, so a move seen only in two lists is given as a span, never as a day.
- **Dots count.** An auto-filled password was filled in for the person, so it counts as read. "Could have read" is worded apart from "read".
- **It says when it cannot tell.** If a vendor forces new passwords and the vault's is too old, or the log starts too late, the answer is a question.
- **Closed means read back.** An AWS report made before the change proves nothing, so the row waits for the next one. Pressing twice sends nothing twice.

![The open shared login and the three ways to close it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/who-still-knows-the-password/docs/detail.png)

## The count

A generator makes 90 departures and moves and 14 shared logins. It keeps its own record of who really saw which password, which the checker never gets. The rules were written on one seed. These figures come from another, and a test fails if they differ from a run.

| On the same cases | Today's list | With the history |
|---|---|---|
| Still known and found | 98 | 104 |
| Still known and missed | 22 | 0 |
| Still known, answered cannot tell | 0 | 16 |
| Called open without reason | 104 | 100 |
| Cannot tell, all cases | 0 | 50 |

"Today's list" changes whatever the person can open on the day they leave or move. The gain in found cases is small here, and the history still calls 100 cases open that were never seen. What it changes is the missed column. None are missed on this seed; on the seed the rules were written on, 2 are, because a colleague told somebody the password.

## Who runs it this way

The rule is to change shared passwords when someone leaves a group, and to treat a move like a departure. These pages are where to check it. **They could not be opened from the machine this was built on**, so their wording is not confirmed here:

- [NIST SP 800-53, AC-2, account management](https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-2/)
- [45 CFR 164.308](https://www.law.cornell.edu/cfr/text/45/164.308) and [164.312](https://www.law.cornell.edu/cfr/text/45/164.312): termination procedures and unique user identification
- [Bitwarden event logs](https://bitwarden.com/help/event-logs/), [import form](https://bitwarden.com/help/condition-bitwarden-import/) and [hidden fields](https://bitwarden.com/help/collection-permissions/)
- [AWS credential report](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_getting-report.html), [Google Workspace users](https://developers.google.com/workspace/admin/directory/reference/rest/v1/users), [Slack SCIM](https://docs.slack.dev/admins/scim-api/)

Nothing shows that any company uses exactly this calculation.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[http.server]
  S --> O[Visitor's copy: stand-in systems]
  F[Clinic files] --> K[Who knows it]
  K --> O
  O --> X[Access review CSV]
  G[Generator with its own record] --> K
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 standard library, `http.server` |
| Page | One HTML file with its own script and style |
| Data | CSV and JSON files, each visitor's copy in memory |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/who-still-knows-the-password
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src python -m whoknows   # http://localhost:8080
```

## Technical details

- **Privacy:** no sign-in and no upload. A cookie holds a random number. Nothing is written to disk.
- **Passwords:** the sample files hold no password value, and the loader removes that field before anything reads a file.
- **Limits:** no vendor is connected. The files have the vendors' form. Apps outside them, saved browser passwords and open sessions are not checked.
- **Assumptions:** the roster holds only the latest team change. Only the password valid today matters, not earlier ones. A password told by a colleague leaves no trace in any file.
- **Left out:** onboarding, tickets and sign-in, to keep one job.
- **Choice made:** "could have read" counts as known. Counting only logged reads would raise fewer false alarms and miss the unlogged ones.
- **At ten times the size:** keep the events in a database, indexed by person and login.
- **Legal:** a real one holds staff names and access records, so it needs a retention period and restricted access under the privacy law that applies.
