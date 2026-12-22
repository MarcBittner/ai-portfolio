# azure-private-path-troubleshooter

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://azure-private-path-demo.tanglement.dev

![a blocked connection traced hop by hop](docs/screenshot.png)

A cloud engineer on a government program gets a ticket: one system can no longer reach another. This demo shows which step of the connection blocks it, tests a proposed fix, refuses the fix if it weakens security, and writes the request for the change board. The network, the tickets and every address are invented.

## Try it
1. The page opens on **INC-4182**. The path trace shows a red **DNS** box: the Key Vault zone is not linked to the data network.
2. Press **Enable public access on the vault**. The connection would work, but the page says **Gate refused** and lists the failed checks.
3. Press **Link the private DNS zone to the data VNet**. It says **Gate passed** and shows the Terraform.
4. Press **Write change request** for the cause, the change, the checks, how to verify it and how to roll back.
5. Pick **INC-4190**, **INC-4203** or **INC-4217** on the left. They fail at a source rule, a destination rule and a route.

## Why it is built this way
- The trace follows the order an engineer checks by hand (name lookup, outbound rule, route, inbound rule), so the answer can be verified in the portal.
- Every fix is applied to a copy of the network and then traced again. Connections that must stay closed are traced too, because the fast fix is often the unsafe one.
- The same check runs as a command, so a merge request pipeline can stop an unsafe change before anyone applies it.
- No language model is involved. The same ticket always gives the same answer.

## Technical details
- Python 3.11 and FastAPI (`/docs`), one HTML page with plain JavaScript.
- `engine.py` evaluates private DNS zone links, hub and spoke peering, NSG rules by priority (with Azure's default rules) and public network access.
- Guardrails are labelled with NIST 800-53 control ids (SC-7, AC-4, CM-3). They are a few checks, not a compliance assessment.
- `terraform/` holds the network resources the fixes attach to (azurerm 4). `gitlab/.gitlab-ci.yml` is a sample pipeline and is not run by this repository.
- Tests (pytest) cover the blocking hop of each ticket, rule priority, the gate's verdicts and exit code, and the API.
- Not included: any connection to a real Azure subscription, route tables, firewalls, application security groups, sign-in.

```sh
pip install -e . && uvicorn privpath.api:app --port 8080
```
