# AWS estate change desk: check a change before you make it

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aws-estate-change-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company with data clients is splitting one crowded AWS account into several. The engineer
needs to know which certificate expires next, whether a new firewall rule will stop a paying
client, and what stands in the way of moving a system. This desk helps with all three.

**Live demo: [aws-estate-change-desk-demo.tanglement.dev](https://aws-estate-change-desk-demo.tanglement.dev)**

The company, domains, systems and traffic are invented.

![Certificate inventory with expiry dates and problems listed per domain](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-estate-change-desk/docs/main.webp)

## Try it

1. On **Certificates**, press **Plan fix** beside **files.example.com**. You get a change notice and Terraform for a new certificate with an expiry alarm.
2. Press **Edge rules**. Set **Login limit (per IP, 5 min)** to 50 and **API limit (per IP, 5 min)** to 300. Tick **Stop scripted user agents** and **Stop SQL injection**, then press **Replay traffic**. It shows 936 of 1176 attack requests would be blocked, and so would all 640 requests of a client's batch download.
3. Type 203.0.113.40 into **Client addresses to allow** and press **Replay traffic** again. No legitimate request is matched now. The login attack spread across many addresses still gets through.
4. Press **Account moves**, leave "Client portal" selected and press **Check the move**. It reads **Not ready to move** because the address range overlaps the main account.
5. Change **New VPC range** to 10.20.16.0/20 and press **Check the move** again. It reads **Ready to schedule** and shows the Transit Gateway Terraform.

## Screens

| Screen | What it does |
|---|---|
| Certificates | Lists certificates with expiry and name problems, and plans a fix |
| Edge rules | Replays ten minutes of traffic against limits and rules, then writes WAF Terraform and Cloudflare rules |
| Account moves | Lists blockers and to-dos for moving a system to another account, with a change notice |

## Why it is built this way

- **WAF rules can be tried before they block.** The action starts at count only, and the replay shows who would be hit. Limit: the traffic is invented, nothing makes you try count only first, and one Cloudflare step names no count action.
- **A renewed load balancer certificate that is not served is attached, not reissued.** The plan attaches the certificate ACM already holds instead of requesting one. Limit: this needs a DNS validated ACM certificate with more days left than the alert window and a matching name, and the plan always assumes a load balancer.
- **A blocked move gets no Terraform.** The notice and the list of blockers still appear. Limit: a new range is compared with account, main and shared blocks, not with other systems' ranges, so reusing the reporting system's range passes.
- **Wildcard names are matched strictly.** `*.example.com` covers one label, so it does not cover api.data.example.com. Limit: it compares names only, and does not fetch a live certificate.

![A client's batch download caught in the traffic replay](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-estate-change-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Certificate review]
  A --> E[Traffic replay]
  A --> M[Move assessment]
  C --> N[Change notice and infrastructure code]
  E --> N
  M --> N
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, plain HTML and JavaScript |
| Data | Invented certificates, traffic and systems written in the Python files |
| Output | Infrastructure code for certificates, listeners, DNS, alarms, WAFv2, VPC and Transit Gateway, and Cloudflare rule text |
| Tests | pytest, with `python-hcl2` to parse the generated code |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/aws-estate-change-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn estatedesk.app:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no database and no sign-in. Certificates you add live in the browser tab and are sent with certificate requests.
- **Allowed addresses:** an allowed address skips the replay's rules, SQL injection included.
- **Rate limits:** the replay counts a sliding five minute window per address, login and API apart. It is a simple model, and AWS WAF itself counts approximately.
- **Dates:** expiry dates are worked out from today, so the days left stay the same.
- **API:** FastAPI serves its interactive pages at `/docs`. `GET /health` answers a platform check.
- **Tests:** they cover wildcard matching, certificate problems, the rate window, overlap and DMZ blockers, several endpoints, and that generated Terraform parses.
- **Not included:** reading a live AWS or Cloudflare account and applying anything.
