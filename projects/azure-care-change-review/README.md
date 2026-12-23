# azure-care-change-review

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://azure-care-change-review-demo.tanglement.dev

![review of a change that runs the care API in one region](docs/screenshot.png)

A care team looks up members' care plans and medical records on a cloud platform in Azure. A small change to that platform can open the data to the internet, or leave the team locked out when a region fails. This demo reviews each proposed change before it ships: is member data still protected, can care go on if a region is lost, and what does it cost. The platform, data and prices are invented.

## Try it

1. The page opens on **Save money: run the care API in one region**. It reads **Blocked: 1 recovery target missed**. Under **If East US 2 is lost**, opening a care plan takes 120 minutes against a 90 minute target.
2. In **Proposed change** pick **Let a reporting vendor query the database**. The first safeguard reads **FAIL** and names the database server and the firewall rule.
3. Pick **Add capacity for open enrollment**. It reads **Ready for a second engineer to approve**, and **Monthly cost** goes from $3,642 to $4,138.
4. Pick **Main branch today (no change)**, open **Edit the Terraform**, choose `data.tf` in **File**, change `"Automatic"` to `"Manual"` and press **Review change**. A recovery target is now missed. **Undo my edits** puts it back.
5. Press **Download change record** for the checks, the outage result, the cost, the failover runbook and the diff in one file.

## Why it is built this way

- The review reads the Terraform itself, so the answer follows what would be built, not what a ticket says.
- A safeguard can pass while care still stops. The one-region change breaks no security rule, so the outage drill is a separate gate.
- Each check names the HIPAA Security Rule standard and SOC 2 criterion it supports. It is a pointer for a reviewer, not proof of compliance.
- The failover runbook is generated from the same code, so it cannot describe a second region that is no longer there.

## Technical details

- Terraform for the `azurerm` provider 4.x: App Service in two regions, Azure SQL with a failover group, geo-zone-redundant storage, Front Door with a web firewall, Key Vault, Log Analytics and alerts. It is in `src/carereview/infra/`.
- Python 3.11, FastAPI, `python-hcl2` to parse the Terraform, one static page. No database, and nothing a visitor types is saved.
- Tests cover every listed change, one broken safeguard at a time, a hand edit and the API errors.
- Not included: nothing is deployed to Azure and no `terraform plan` is run. The parser follows `for_each` over local region maps only, not variables or modules. Recovery minutes and prices are fixed planning assumptions.

```sh
docker build -t azure-care-change-review . && docker run -p 8080:8080 azure-care-change-review
```
