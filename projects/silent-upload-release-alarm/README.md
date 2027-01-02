# Would your release alarm notice lost videos?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://silent-upload-release-alarm-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

For the engineer who releases a sports video site on a busy Saturday. PHP, the language of the
site, can drop an athlete's video and still answer OK. This page shows whether your alarm would
stop such a release, and who has to send their video again.

**Live demo: [silent-upload-release-alarm-demo.tanglement.dev](https://silent-upload-release-alarm-demo.tanglement.dev)**

The site, athletes, releases and traffic are made up. PHP's answers are real, recorded beforehand.

![The release stopped early, with the minute-by-minute picture](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/silent-upload-release-alarm/docs/screenshot.png)

## Try it

1. Press **Release it**. The alarm watches server errors. The page reads "Not stopped" with 299 videos lost.
2. Change the first choice to **uploads without a saved video** and press **Release it** again. It stops at 9:04 with 9 lost.
3. Read the price below the picture: this alarm also stops 12 of 30 good releases. Change **5** percent to **50** and release again: 2 of 30.
4. Open **What PHP really answered for one lost video**, then **The setting for this alarm**.

## What it does

| Part | What it does |
|---|---|
| Alarm sentence | What to watch, how high, and in how many of the last 5 minutes |
| Result and picture | Whether it stopped, videos lost, uploads tried and saved each minute |
| Price line | The same alarm on 60 saved releases |
| Athlete list | Numbers, times and sizes of lost videos, to copy |
| Setting | Terraform for the alarm and the ECS service it guards |
| `python -m alarmcheck alarm.json` | Ends with 1 when an alarm misses more bad releases than agreed |

## Why it is built this way

- **The loss is real.** `php/record.py` sent files of 1 to 70 MB to one ordinary upload page on PHP 8.3 and 8.4, one container per version, and saved what happened.
- **A try is counted before PHP.** A file larger than `post_max_size` reaches the code as nothing at all, so a counter inside the code stays at zero.
- **One version at a time.** The new version gets 1 in 10 uploads. Mixed with the old one, losing most of them looks like a small problem.
- **An alarm is judged only after its minute is over.** Videos lost until everyone is back are counted and listed.
- **The comparison is fair.** Each error-count alarm was also tried at every limit:

| Alarm | Bad stopped, 40 used to choose | Good stopped | Bad stopped, 20 kept aside | Good stopped |
|---|---|---|---|---|
| Server errors, above 5% in 3 | 3 of 20 | 0 of 20 | 1 of 10 | 0 of 10 |
| All 4xx and 5xx, best: above 50% in 3 | 4 of 20 | 0 of 20 | 1 of 10 | 0 of 10 |
| Unsaved uploads, above 50% in 3 | 16 of 20 | 0 of 20 | 10 of 10 | 2 of 10 |
| Unsaved uploads, above 5% in 3 | 20 of 20 | 7 of 20 | 10 of 10 | 5 of 10 |

No setting is right on all 60. At 50% the four misses lose only files over 30 MB.

![What PHP answered for one lost video, and the setting](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/silent-upload-release-alarm/docs/detail.png)

## Who runs it this way

Amazon ECS can send a share of traffic to a new version, watch CloudWatch alarms and roll back.
The names used here were read in the
[ECS service setting](https://raw.githubusercontent.com/hashicorp/terraform-provider-aws/main/website/docs/r/ecs_service.html.markdown),
the [alarm setting](https://raw.githubusercontent.com/hashicorp/terraform-provider-aws/main/website/docs/r/cloudwatch_metric_alarm.html.markdown)
and Amazon's published descriptions of
[ECS](https://raw.githubusercontent.com/boto/botocore/develop/botocore/data/ecs/2014-11-13/service-2.json) and
[CloudWatch](https://raw.githubusercontent.com/boto/botocore/develop/botocore/data/cloudwatch/2010-08-01/service-2.json).
PHP rules: [the manual's source on settings](https://raw.githubusercontent.com/php/doc-en/master/appendices/ini.core.xml)
and [on uploads](https://raw.githubusercontent.com/php/doc-en/master/features/file-upload.xml).
The official image ships [sample settings files only](https://raw.githubusercontent.com/docker-library/docs/master/php/content.md).

Many sites send large videos straight to storage, past PHP. This page is about short clips sent
through the site itself. The rule holds for both: count what arrived, not what was answered.

## Architecture

```mermaid
flowchart LR
  P[php/record.py on real PHP] --> S[answers.json]
  S --> R[releases.py: traffic and 60 releases]
  B[Static page] --> A[FastAPI]
  A --> L[alarm.py: the rule]
  R --> L
  A --> T[terraform.py: the setting]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with plain JavaScript and SVG |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | Two JSON files, no database |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11.

```bash
cd projects/silent-upload-release-alarm
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m alarmcheck alarm.json
uvicorn alarmcheck.app:app --port 8080
```

Then open http://localhost:8080. `python php/record.py` records PHP again and needs Docker.

## Technical details

- **Privacy:** no sign-in, no stored input. The page sends only the three alarm choices.
- **Limits:** PHP ran on its built-in web server, so a web server's own size limit is not covered.
- **Rule limits:** only the last 5 minutes are judged. The setting fills empty minutes with zero, so none is missing. Amazon's delay in collecting numbers is not counted.
- **Terraform:** checked with `terraform fmt`. `terraform validate` was not possible here, and it was never applied.
- **Pipeline:** `bitbucket-pipelines.yml` runs the alarm test. Bitbucket reads it from a repository's root.
- **Data:** invented from a fixed seed. 20 releases were kept aside when defaults and texts were chosen.
- **Assumptions:** 15 or 40 uploads a minute, 1 minute to put everyone back, targets of 10 and 15 minutes.
- **Left out:** live AWS, real video, other monitoring tools, uploads straight to storage.
- **Main choice:** recorded PHP answers with computed traffic, not a PHP server behind the page.
- **At ten times the size:** busier minutes give steadier percentages, and the 60 scores would be computed ahead.
- **Personal data:** the demo holds none. A real site holds videos of minors, with legal duties not assessed here.
