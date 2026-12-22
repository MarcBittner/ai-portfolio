# hosting-operations-review

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://hosting-operations-review-demo.tanglement.dev

![operations review screen](docs/screenshot.png)

A company that runs home care software has bought two other platforms. Some servers sit in colocation, some on AWS, and each team worked its own way. The person who leads site reliability needs one view: which services are missing their promise, which changes are safe to ship, what to tell customers during an incident, and whether the hosting bill fits the budget. The company, services and figures are invented.

## Try it

1. Press **Reset sample data**. **State aggregator visit feed** shows **spent, frozen** and lists the practices it is missing.
2. Under **Change approvals**, **CHG-214** has a greyed **Approve** button and says why. Type a rollback step in its box and press **Save rollback**: the rollback reason goes away, but the spent error budget still blocks it.
3. On the **Visit clock-in (EVV)** row press **Show alarms** to see the CloudWatch burn-rate alarms for that target, written as Terraform.
4. Under **Open incident** press **Draft status update with AI**. The line under the draft says who wrote it and what was checked. Nothing is sent.
5. Under **Cloud and hosting budget, per month** press **Add to plan** on the first two savings. The forecast goes from $8,500 over budget to $2,600 under.

## Why it is built this way

- Every platform is measured the same way, wherever it runs. That is how acquired teams end up with one practice.
- A spent error budget blocks a change in the API, not only on screen, so the rule cannot be clicked around.
- Alarm thresholds are generated from the service target, so two teams cannot drift apart by hand-editing them.
- A language model writes the status update and code checks it. A draft that misses the facts or claims a fix is replaced by a fixed template, and the screen says so.

## Technical details

- Python 3.11 and FastAPI (`/docs` lists the API). The page is one HTML file with plain JavaScript.
- Data is held in memory and returns to the sample on reset or restart. Visitors share it.
- Rules for error budget, change risk, alarms and spend are in `src/hostops/rules.py`; the model call and its check are in `src/hostops/ai.py`.
- Tests: pytest covers the freeze and rollback rules, the alarm thresholds, the savings arithmetic and the draft check.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: sign-in, live metrics, a real AWS account, sending messages. The Terraform is shown, not applied.

```sh
docker build -t hosting-operations-review . && docker run -p 8080:8080 hosting-operations-review
```
