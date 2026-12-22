# aws-estate-change-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://aws-estate-change-desk-demo.tanglement.dev

![certificate inventory screen](docs/screenshot.png)

A company with data clients is splitting one crowded AWS account into several. The engineer doing it needs to know which certificate expires next, whether a new firewall rule will block a paying client, and what stops a system from being moved. This desk answers those three and writes the infrastructure code and the change notice for each answer. The company, domains, systems and traffic are invented.

## Try it

1. Open the **Certificates** tab. Press **Plan fix** beside **files.example.com**. You get a change notice and Terraform for a new certificate with an expiry alarm.
2. Press **Edge rules**, then set **Login limit (per IP, 5 min)** to 50 and **API limit (per IP, 5 min)** to 300. Tick **Stop scripted user agents** and **Stop SQL injection** and press **Replay traffic**. Most attacks are caught, and so are all 640 requests of a client's batch download.
3. Type 203.0.113.40 into **Client addresses to allow** and press **Replay traffic** again. No legitimate request is matched now. The stuffing spread across many addresses still gets through.
4. Press **Account moves**, leave **Client portal** selected and press **Check the move**. It reads **Not ready to move** because the address range overlaps the main account.
5. Change **New VPC range** to 10.20.16.0/20 and press **Check the move** again. It reads **Ready to schedule** and shows the Transit Gateway Terraform.

## Why it is built this way

- Rules are replayed against traffic before they block anything, and they start in count mode. A limit that stops an attacker can also stop your largest client.
- A certificate renewed in ACM but not yet served is reported as its own fault, because the inventory alone would call it healthy. The fix attaches the existing certificate and does not request another.
- A move with a blocker produces no Terraform. Overlapping ranges and snapshots under the AWS managed key cannot be fixed during the change window.
- Plain code makes every decision, so the same input always gives the same notice.

## Technical details

- Python 3.11 and FastAPI (`/docs`), with a plain HTML and JavaScript page. No database: added certificates live in the browser tab.
- Generates Terraform for the AWS provider (ACM, Route 53, CloudWatch, WAFv2, VPC, Transit Gateway) and rule expressions for Cloudflare.
- Tests cover wildcard name matching, each certificate fault, the sliding five-minute rate count, the move blockers and the HTTP endpoints, and check that the generated Terraform parses.
- The rate limit replay is a simple model. Real AWS WAF counts approximately and reacts with a delay.
- Not included: reading a live AWS or Cloudflare account, applying anything, sign-in.

```sh
docker build -t aws-estate-change-desk . && docker run -p 8080:8080 aws-estate-change-desk
```
