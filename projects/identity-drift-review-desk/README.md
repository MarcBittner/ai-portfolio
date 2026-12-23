# identity-drift-review-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://identity-drift-review-desk-demo.tanglement.dev

![code and live settings side by side](docs/screenshot.png)

A company keeps its sign-in and access settings in Terraform, but people still change them by hand in the admin screens. This desk shows the person who owns identity what no longer matches, writes the pull request that settles it, lists the steps when someone joins, moves or leaves, and builds the evidence an auditor asks for each quarter. All people and settings are invented.

## Try it

1. On **1. Code vs. live**, pick **Revert live to code** in the Decision column for `raj.patel is in aws-admins`, and **Adopt into code** for `github-signon factor mode`.
2. Press **Build pull request**. You see the Terraform diff, one live setting to be restored, and **second reviewer required** because the adopted change drops MFA.
3. Open **2. Joiners, movers, leavers**, press **dana.cole: Bioinformatics analyst leaves today**, then **Check nothing is left open**. Two manual steps are still open. Tick both **done by hand** boxes and press it again to close the ticket.
4. Open **3. Quarterly access review**. With **Reviewing as** set to `sofia.marek`, press **Revoke** on every row. The `sofia.marek` row is refused, so switch to `omar.haddad` and revoke that one.
5. Press **Produce auditor evidence**. You get the list of removals, a fingerprint of the reviewed population and a CSV to download.

## Why it is built this way

- The expected state is read from the Terraform files themselves, so the screen cannot disagree with the code.
- After writing a diff, the desk reads the edited Terraform again and checks that only the adopted differences went away.
- Adopting a change that loosens a control is marked for a second reviewer. Reverting never changes the code.
- Apps without SCIM stay open as manual steps until someone ticks them, because that is where leavers keep access.
- A review cannot be signed with rows missing, by the person whose access it is, or with flagged access kept without a reason.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), one HTML page with plain JavaScript.
- Terraform is parsed with `python-hcl2`. The Okta blocks use Okta provider resource names. The Opal blocks are a simplified shape, not the Opal provider's full schema.
- The live tenant, HR events and access list are a JSON file. Nothing connects to Okta, Opal or any other service, and Terraform is never run.
- No state is kept on the server. Your decisions live in the browser and reload resets them.
- Tests (pytest): each drift item adopted alone, pull request output, leaver and mover plans, review refusals and evidence contents.
- Not included: sign-in, real connectors, `terraform plan`, stored review history.

```sh
docker build -t identity-drift-review-desk . && docker run -p 8080:8080 identity-drift-review-desk
```
