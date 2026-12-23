# conditional-access-change-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://conditional-access-change-gate-demo.tanglement.dev

![policy change screen](docs/screenshot.png)

A clinic network wants stricter sign-in rules. One wrong rule can stop nurses at a shared workstation, cut off a lab results job overnight, or lock the administrators out too. This tool shows who would be refused before the rule is switched on, and refuses to switch it on while that list is dangerous. The clinic network and every account are invented.

## Try it

1. The page opens on **Require a compliant device for all staff**. It reads **BLOCKED**, with 17 accounts in the table and the reason for each.
2. Tick **Emergency access accounts** and **Unattended service accounts**. It stays **BLOCKED**: 13 clinic and outreach accounts would still be refused. Set **Rollout ring** to **Pilot: IT engineers only** and it reads **SAFE TO ENFORCE**.
3. Press **Approve and enforce**: refused, the rule has not run in report-only. Press **Run in report-only**, then **Approve and enforce**. Open **Terraform and Microsoft Graph request for this step** to see the same rule as code.
4. Open **Privileged access**, choose **eng02** as **Engineer** and **Global Administrator** as **Role**, and press **Request and approve**: refused, nobody approves their own request. Set **Approver** to **eng01** and press it again. **Advance clock 4 hours** removes the role.
5. Open **Joiners and leavers** and press **Run automation**. The leaver's sign-in is disabled, then one call fails and an alert names what is left. Press it again to finish. **Audit evidence** lists every decision and refusal.

## Why it is built this way

- A change is judged against how each account usually signs in, because a rule that reads well can still refuse the people who treat patients.
- Unknown device state counts as not compliant, so a gap in the records blocks the change instead of passing it.
- Enforcement needs the exact same rule to have run in report-only, and a second person. Changing the ring or an exclusion makes it a new rule.
- A leaver is disabled and signed out before group cleanup, so a failure part way leaves no open door. Running the job again is safe.

## Technical details

- Python 3.11 and FastAPI (`/docs`), with a plain HTML and JavaScript screen. One container.
- `policy.py` holds the what-if check and renders each rule as a Terraform `azuread_conditional_access_policy` and a Microsoft Graph request body. `terraform/` holds the three rules as committed code, and a test fails if it drifts from the renderer.
- `store.py` holds the rollout gate, time-limited roles, the joiner, mover and leaver run, and a log in which each entry carries the hash of the one before it.
- Tests (pytest) cover the gate, the exclusions, the approval and report-only rules, role expiry, the failed call and re-run, log tampering and the committed Terraform.
- Not included: a connection to a real tenant (Graph calls are shown, never sent), sign-in to this tool (the engineer and approver are chosen on screen), and saved data. State is shared by all visitors and resets on restart.

```sh
docker build -t conditional-access-change-gate . && docker run -p 8080:8080 conditional-access-change-gate
```
