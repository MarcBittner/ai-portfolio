# support-agent-product-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://support-agent-product-desk-demo.tanglement.dev

![a reviewed support conversation with its calibration result](docs/screenshot.png)

A video generation tool puts an AI agent in front of customers: failed clips, double charges, watermarks, cancellations. Someone has to own that agent like a product. This desk lets that person read what it said, score it, test a fix before customers meet it, rank the work and report the week. All data is invented.

## Try it

1. Press **Reset sample data** and open **C-2042** in *Today's review queue*. The agent got nothing right, so leave every box empty and press **Save score**. You see how far you agree with the team lead, and **Where the fix belongs: Escalation rule**.
2. Press **Test a fix**. Tick **Duplicate or disputed charge** and **Any message that mentions money or credits**. The result reads **Blocked**: the broad rule breaks conversations that work today, and **Publish to the agent** is off.
3. Untick the money or credits rule and tick **Failed generation**. The result reads **Safe to publish**. Press **Publish to the agent**.
4. Open **3. Roadmap**. Set *Return credits for failed generations* to **Shipped**. Then press **Brief for Product** on *Renders stuck in queue* to get volume, impact, an example and a recommended fix.
5. Open **4. Weekly report** for containment, escalation rate, CSAT, what drove them, and what shipped.

## Why it is built this way

- A change is published only if it fixes at least one test conversation and breaks none. The server enforces it, not just the button.
- A roadmap project that changes the agent cannot be marked Shipped until that change is live.
- The agent here is scripted, so every rule's effect is visible and repeatable. A real agent would be tested the same way, with a model in place of the script.
- Priority is a weighted sum of ticket volume, customer impact and revenue at risk, with the weights on screen so they can be argued about.

## Technical details

- Python 3.11 and FastAPI (`/docs`), one HTML page with plain JavaScript. Weekly numbers come from SQL over an in-memory SQLite table; the queries are shown on the report.
- One Docker image. State is in memory, shared by visitors, and resets on restart.
- Tests: pytest covers calibration, the publish gate, the shipping rule, ranking, the report and bad input.
- Not included: a connection to a support platform, a language model, sign-in. Publishing does not change the past weeks' numbers.

```sh
docker build -t support-agent-product-desk . && docker run -p 8080:8080 support-agent-product-desk
```
