# Should the new sign-in reach more shops?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://passkey-rollout-group-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)

A manager is about to give more shops a sign-in without a password. The totals look good. This page
checks five kinds of shop one by one and says who may have it next.

**Live demo: [passkey-rollout-group-check.demo.tanglement.ai](https://passkey-rollout-group-check.demo.tanglement.ai)**

The product, its shops, the team and all figures are made up.

![The answer: stop, with the speed and quality figures and five groups of shops](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/passkey-rollout-group-check/docs/screenshot.png)

## Try it

1. Press **Check before tomorrow**. The answer is stop: shops that share one counter computer get in on the first try 61 times in 100, before 92. All shops together went from 93 to 94.
2. Under **Who gets it next?** choose **All but shared-computer shops** and press again. The answer is go, and 620 shops wait, with an owner and a day to look again.
3. Choose **All, password first if shared** and press again. The answer is not yet, because no shop has tried that version. The page gives the size of the smallest trial that could settle it.
4. Press **Show the test results** to see both ways judged on 1,200 prepared releases, with every miss linked.

## What it does

| Part | What it does |
|---|---|
| Answer | One sentence: go, stop or not yet |
| Two figures | Days from finished code to the shops, beside the share of shops that get in |
| Five groups | Shops, old, new, and fine, broken or cannot tell yet |
| People line | Who owns the service, and whether the stand-in has done this lately |

## Why it is built this way

- **Groups are filed before the release.** `filed.json` carries a date, five groups and each shop's group. An event from any other group is refused, so nobody can go looking for a bad group afterwards.
- **Shops are counted, not tries.** A shop counts as getting in when its first try of the day works on most of its days. One shop that tries 60 times weighs as much as any other.
- **The check never claims a reason.** It counts tries that never finished, finished only with the password, or took over two minutes. A shop that failed and was not seen again keeps failing for the rest of the week.
- **New and old run on the same days, by lot.** A bad Wednesday hits both. Each group gets a range for the difference (Newcombe's method), at 99% so that five groups do not mean five times the luck. Broken: surely worse, and by 10 points or more. Fine: surely not 10 points worse.
- **A version nobody tried has no answer.** Shared computers with the password first are a different product from what was tried.

![The third answer: not yet, with the smallest trial that could settle it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/passkey-rollout-group-check/docs/detail.png)

## How it did on prepared releases

60 releases and their right answers were committed before the check. Each is drawn 20 times with fixed seeds. The usual way here: one success figure for all traffic, new against old, stop when more than 2 points lower.

| | This check | The usual way |
|---|---|---|
| Broken group let through | 0 of 420 | 220 of 420 |
| Good release stopped | 2 of 660 | 163 of 660 |
| Said cannot tell yet | 623 of 1,080 | 0 of 1,080 |

The usual way decides after one day and never hesitates. It also stops far more of the small falls of 3 to 5 points, which this check is not made to see. `sh bench/again.sh` makes the count again in under a minute.

## Who runs it this way

- [Google's reliability workbook](https://sre.google/workbook/canarying-releases/): give a small part of the users the new version first, beside a control group; comparing before with after is risky.
- [Flagger](https://docs.flagger.app/usage/how-it-works) (its example watches one request success rate) and [Argo Rollouts](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/) (a result can be inconclusive, which pauses the release).
- [The passkey standard](https://www.w3.org/TR/webauthn-3/): `NotAllowedError` is "a catch-all error", so the check claims no reason. [Which devices can use a passkey](https://passkeys.dev/device-support/) and [the terms](https://passkeys.dev/docs/reference/terms/).
- [Passkeys in ASP.NET Core](https://learn.microsoft.com/en-us/aspnet/core/security/authentication/passkeys/), .NET 10 or later.
- [Delivery metrics](https://dora.dev/guides/dora-metrics/): several figures with "a healthy amount of tension between them".
- [Wilson's range](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm) and [Newcombe's range for a difference](https://www.statsmodels.org/stable/generated/statsmodels.stats.proportion.confint_proportions_2indep.html). The check's own function gives the same result as statsmodels on the published example.

ASP.NET Core 10 has passkeys built in. Three moments there would write these events: making the request options (`MakePasskeyRequestOptionsAsync`) writes `challenge_sent`, a successful `PasskeySignInAsync` writes `assertion_ok` and `signed_in`, and opening the password form writes `fallback_password`. The page writes `started`. No .NET code was run.

## Architecture

```mermaid
flowchart LR
  S[Python server: files only] --> B[Page: app.mjs]
  F[(week, groups, record, choices)] --> S
  B --> C[check.mjs in the browser]
  C --> B
  R[60 releases] --> N[Node: same check.mjs and usual.mjs] --> A[answers.json] --> P[count.py] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Check | One JavaScript file, no packages |
| Page | HTML, CSS, JavaScript |
| Server | Python 3.11, standard library |
| Tests | `node --test`, pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/passkey-rollout-group-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m rolloutcheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no cookies, nothing a visitor does is sent back or stored.
- **Limits:** it judges a release from events. It signs nobody in and releases nothing.
- **Data:** `tools/make_week.py` writes the week, with repeats, device clocks an hour off, a shop that changed groups and a fault on one day.
- **Tests:** without Node, pytest reports the JavaScript tests as not run.
- **Assumptions:** each shop is in one group, known beforehand, and the collector stamps every event on one clock.
- **Left out:** payment links, a release button, messages, scores of people.
- **Main choice:** a fixed list of groups and a range per group. Not taken: searching for bad groups afterwards, which always finds one.
- **Ten times the size:** count shop results where the events are stored and send the check only the counts.
- **People's data:** none here. For real events, settle where they are kept, for how long and under which payment and privacy duties.
