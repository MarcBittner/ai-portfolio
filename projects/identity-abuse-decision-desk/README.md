# identity-abuse-decision-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://identity-abuse-decision-desk-demo.tanglement.dev

![method comparison for SMS pumping](docs/screenshot.png)

A company that sends login codes and verifies sign-ups has to decide, for every request, whether to trust it. More of those requests now come from AI agents, some acting for real customers and some pretending to. This demo compares five ways to catch SMS pumping, account takeover and sign-up abuse, prices their mistakes, and records each decision. All data is invented.

## Try it

1. Choose **SMS pumping** under **Abuse type**. The line above the table says **Use: Supervised model**, and the table shows what each method catches and costs.
2. Set **Cost of blocking a good customer ($)** to 20 and press **Compare methods**. The line changes to **Use: Rules**.
3. In section 2, compare the two rows under **Offline against live**. The offline report catches far more fraud than the same model does live.
4. In section 3, press **Open** on *A customer's own AI agent opens an account for them*. The human-or-bot check blocks it and this desk allows it. Press **Investigate with agent** to see each lookup.
5. Open *An AI agent posing as a customer*, press **Investigate with agent**, type a **Reason**, press **Record decision**, then **Verify log**.

## Why it is built this way

- Block lines are picked on one period and measured on a later one. A line picked and measured on the same data flatters every method.
- Rules win when they cost within 10% of the best method, because a rule is easier to explain to a regulator and to change during an attack.
- The investigating agent can only run fixed read-only lookups. Code chooses the action. A language model writes the note, and a note with a number or an action that is not in the facts is thrown away.
- Text that arrives inside a request never reaches the model, and cases from the European Union are not sent to it at all.

## Technical details

- Python 3.11, FastAPI (`/docs`), SQL window functions over SQLite, scikit-learn logistic regression.
- Features are computed twice in `features.py`: point-in-time, as production would see them, and over the whole day, to show the gap.
- The data is generated at start-up from a fixed seed: 60 days, with fraud confirmed 1 to 21 days after it happens.
- The decision log is a hash chain held in memory. It is shared by visitors and resets on restart.
- Tests cover the feature windows, the method choice, late labels, the note checks, data residency and the log, and run in CI.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the note is written by code.
- Not included: streaming ingestion, a feature store, a model registry, drift alerts, sign-in.

```sh
docker build -t identity-abuse-decision-desk . && docker run -p 8080:8080 identity-abuse-decision-desk
```
