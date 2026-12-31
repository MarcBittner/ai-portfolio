# Does a shorter alarm list still catch every attack?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://small-alarm-case-replay.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team gets hundreds of small warnings a day and cannot read them all. This page gathers them into cases, one person or computer each, and checks that the shorter list still holds every real attack.

**Live demo: [small-alarm-case-replay.demo.tanglement.ai](https://small-alarm-case-replay.demo.tanglement.ai)**

Every alarm, person, computer and attack is made up.

![303 alarms a day against 10 cases a day, with all five attacks found](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/small-alarm-case-replay/docs/screenshot.png)

## Try it

1. Read the top: 303 alarms a day, 10 cases a day, and all five attacks still found (71 cases in the week instead of 2121 alarms).
2. Under **An alarm that goes off very often** keep "Windows script run (PowerShell)", drag **Points it scores** from 15 to 5 and press **Try this setting on the week**. The week falls to 35 cases, and "Booby-trapped attachment" is missed.
3. In that attack's row press **Why it was missed**. It names the alarm that would have shown it: the script on Sales laptop 11, Wednesday 10:04.
4. Pick "Several wrong passwords", drag **Points it scores** to 5 and press **Try this setting on the week**. There are 53 cases, and all five are found.
5. Press **Open its case** to see the alarms, their points, the owner and the time to look. **Reset sample data** starts over.

**Show me in 4 steps** walks through the same story.

## What it does

| Part | What it does |
|---|---|
| Top counts | Alarms a day one by one, against cases a day |
| Settings | Points of one noisy rule, and the score at which a case opens |
| Five hidden attacks | How each looks alarm by alarm, and when a case shows it |
| Case view | Alarms, points, MITRE ATT&CK technique, owner and time left |
| Daily and weekly lists | What the team would open each day, and every case |

## Who runs it this way

Splunk calls this risk-based alerting. Its [page on how it works](https://help.splunk.com/en/splunk-enterprise-security-7/risk-based-alerting/7.3/introduction/how-risk-based-alerting-works-in-splunk-enterprise-security) describes risk scores that add up for each asset or identity, with a threshold such as a score of 100 over 24 hours. Elastic [scores the risk of hosts and users from their alerts](https://www.elastic.co/docs/solutions/security/advanced-entity-analytics/entity-risk-scoring). Technique numbers come from [MITRE ATT&CK](https://attack.mitre.org).

This page is its own small Python version of the idea. It is not connected to either product. The daily cap and the fading are choices made here; neither page above describes them.

## Why it is built this way

- **The attacks came first.** `attacks.py` was committed before any rule had points. The points, and the noise mix, were then tuned so that the starting settings find all five.
- **One rule cannot flood a score.** A rule counts at most twice a day on the same person or computer.
- **Old points fade.** An alarm counts in full that day, half the next, a quarter the day after, then nothing.
- **Arrival order changes nothing.** The engine sorts by time and uses whole quarter points. A test shuffles a week five times and gets equal cases.
- **The scoring never sees the answers.** `engine.py` gets alarms, points and the line. Which alarms belong to an attack is kept apart and only used to check the result.

![Why the attachment attack was missed, with the alarm that would have shown it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/small-alarm-case-replay/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|rule, points, line| A[FastAPI]
  A --> R[report.py]
  W[week.py: fixed seed noise] --> R
  T[attacks.py: five attacks] --> W
  R --> E[engine.py: cap, fade, cases]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | Made in memory from a fixed seed; no database |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/small-alarm-case-replay
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m alarmcases
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in and no stored settings. Each request carries its own, so visitors do not affect each other.
- **Limits:** points from 0 to 40, line from 40 to 130. Other fields are refused.
- **Data:** 2121 alarms, seven days, 150 people, 50 computers, 20 rules. Some machines are made to trip the same rules daily.
- **Tests:** cap, fade, shuffled order, the missed attack and its recovery, visitor independence, refused input.
- **Assumptions:** a case takes new alarms for 24 hours; an attack is found when one case holds two of its alarms. Time limits (1 or 4 hours) and three analysts are invented.
- **Left out:** a live link to a security product, closing cases, staff planning, and any AI that investigates.
- **Main choice:** score each person or computer. Not taken: ranking single alarms by severity, which does not join related alarms.
- **At ten times the size:** the week is recalculated in full on every press. It would need running totals per person, rule and day in a database.
- **Legal:** this demo holds only made-up data. Real records about staff are [personal data](https://gdpr-info.eu/art-4-gdpr/) under GDPR, and EU member states may add [employment rules](https://gdpr-info.eu/art-88-gdpr/).
