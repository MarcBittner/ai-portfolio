# Which nightly reports will not reach our partners?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://undelivered-report-forecast.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)
[![OpenSSL](https://img.shields.io/badge/OpenSSL-721412?logo=openssl&logoColor=white)](https://www.openssl.org/)

A pharmacy group sends reports to its partners every night. Each file is signed with a certificate, a digital ID card with an end date. This page says which reports will not arrive in the next 30 nights, what to change, in which order, and until when there is a way back.

**Live demo: [undelivered-report-forecast.demo.tanglement.ai](https://undelivered-report-forecast.demo.tanglement.ai)**

The pharmacy group, partners, jobs, certificates and figures are made up. No AWS account is connected; nothing is changed anywhere.

![The first screen with a worked out answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/undelivered-report-forecast/docs/screenshot.png)

## Try it

1. Leave **Not yet: change nothing** and press **Check the next 30 nights**. 224 of 345 deliveries will not arrive. The first is a Sunday 2:30 AM job that the clock change skips.
2. Under **Inventory count to Partner Birch**, open **Each night, and the same day**. The Friday 8:15 PM file will not arrive. The 6:00 PM file does, because our certificate ends at 7:59 PM.
3. Choose **All partners tonight** and press the button again. 48 will not arrive, 5 cannot be told, and files stop this very evening.
4. Choose **Each partner after it confirms the new one** and check. 13 will not arrive and 4 cannot be told. Read the one-word change, its **Way back** line, and press **Approve**.

**Take the 4-step tour** walks the same path. **Copy the plan** gives the week as text.

## What it does

| Part | What it does |
|---|---|
| Menu and button | Works out all deliveries for one date of the switch |
| Job lines | One card per failing job: first night, partner, reason, what to do |
| The change | One Terraform word per partner, one change per day, its plan and its way back |
| Warning comparison | What Amazon's days-left alarm would name, and what it cannot know |
| Check | Compares every answer with a table that OpenSSL produced |

## Why it is built this way

- **Each delivery, not each certificate.** A send time is turned into an exact second in its own time zone. Then three things are tested: our certificate, the partner's certificate, and what the partner has loaded.
- **Too early breaks files too.** A partner that has not loaded the new certificate refuses it. One that holds only one refuses the old one from the hour it swaps.
- **No answer is not a yes.** That delivery is "Not known" and counted by itself.
- **A second judge.** When the app was built, OpenSSL signed a small file for each delivery and verified it at that second. All 1,376 answers agree. The 4 skipped runs have no second; a hand-written test covers that rule. OpenSSL judges signatures and dates. A separate script picks the certificates it is given.
- **A plan is read before approval.** Only that day's connectors may change, and nothing may be destroyed. A test feeds it a plan that deletes the old certificate and it refuses.

![The change for one day with its way back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/undelivered-report-forecast/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Made-up AWS files] --> E[engine.py]
  E --> V[views.py]
  P[plans.json] --> C[plancheck.py] --> V
  T[openssl_table.json] --> V
  V --> S[server.py] --> B[Page]
  O[check_with_openssl.py] -. when building .-> T
  TF[Terraform test] -. when building .-> P
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript without a build step |
| Server | Python 3.11 standard library, `http.server` and `zoneinfo` |
| Input files | Shaped like EventBridge Scheduler and AWS Transfer Family (AS2) records |
| Change | Terraform with the AWS provider, planned against `mock_provider "aws"` |
| Check | OpenSSL, when building only |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11. The first block needs nothing else.

```bash
cd projects/undelivered-report-forecast
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m reportforecast.server   # http://localhost:8080
```

To rebuild the sample, with OpenSSL 3 and Terraform installed. It makes new keys in `sample/keys`, which git ignores.

```bash
python3 sample/make_sample.py
python3 sample/check_with_openssl.py
terraform -chdir=sample/terraform init
python3 sample/build_plans.py
```

## Who runs it this way

- AWS describes [certificate rotation](https://docs.aws.amazon.com/transfer/latest/userguide/managing-as2-partners.html) as gradual, with a grace period in which old and new are both valid.
- AWS publishes [DaysUntilExpiry](https://docs.aws.amazon.com/transfer/latest/APIReference/API_ImportCertificate.html) per certificate, based on its Inactive Date, with an example alarm at 30 days or fewer.
- In the [provider](https://raw.githubusercontent.com/hashicorp/terraform-provider-aws/main/website/docs/r/transfer_certificate.html.markdown), `active_date` and `inactive_date` are results, not settings. So a switch happens the day the change is approved.
- AWS's [sentence](https://docs.aws.amazon.com/transfer/latest/userguide/managing-as2-partners.html) on how the sender picks among several certificates can be read two ways. One signing certificate per [profile](https://raw.githubusercontent.com/hashicorp/terraform-provider-aws/main/website/docs/r/transfer_profile.html.markdown) avoids the question. The [connector](https://raw.githubusercontent.com/hashicorp/terraform-provider-aws/main/website/docs/r/transfer_connector.html.markdown) names that profile.
- [Mocked providers](https://raw.githubusercontent.com/hashicorp/web-unified-docs/main/content/terraform/v1.13.x/docs/language/tests/mocking.mdx) plan without an account, and OpenSSL's [-attime](https://raw.githubusercontent.com/openssl/openssl/openssl-3.0/doc/man1/openssl-verification-options.pod) checks at a chosen second.
- A schedule time that does not exist is skipped, says the [Scheduler guide](https://docs.aws.amazon.com/scheduler/latest/UserGuide/schedule-types.html).

## Technical details

- **Privacy:** no sign-in, cookie or stored file. What a visitor approves stays in their page.
- **Data:** only report names, such as "Inventory count", and public certificates. A private key given to `aws_transfer_certificate` would reach Terraform's state, so keys are imported outside and the code takes only certificate ids.
- **Limits:** never run on AWS. Not checked: whether a real account accepts two own profiles with one AS2 name. Network faults and receipts are not modelled.
- **Tests:** nine traps with hand-written answers, the plan check, the server, and every delivery against the OpenSSL table.
- **Assumptions:** partners keep the date they gave and load at 9:00 AM Eastern. One certificate in date on a partner profile is enough. A retry runs once, after 30 minutes.
- **Left out:** uploads and a live account connection, so no real data can arrive here.
- **Main choice:** work out each delivery. Running OpenSSL on the demo server was not chosen, because it would need private keys there.
- **At ten times the size:** cache the four results instead of working them out at each press.
- **Personal data and duties:** no data about people is held, so the app creates no duties for such data.
