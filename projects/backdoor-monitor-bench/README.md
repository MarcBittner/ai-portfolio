# backdoor-monitor-bench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://backdoor-monitor-bench-demo.tanglement.dev

![catch rates for four monitors against six ways of writing a backdoor](docs/screenshot.png)

When a model you do not trust writes code, something cheaper has to watch it, and a person can only check a few submissions. This demo asks whether that monitor still catches hidden backdoors once the attacker rewrites them to get past it. It runs three monitors and their average over real Python code and shows which ones hold. The tasks are invented and the monitors are written rules, not language models, so this shows how to run the experiment and is not a finding about any model.

## Try it

1. Wait for the line that starts **Disguise matters**. The **Audit budget** slider reads 30%.
2. In the row **adaptive**, press the cell under **Input prober**. It caught 52% of backdoors in the **plain** row and catches 15% here. The first task, **can_delete**, reads **slipped through**: its trigger is hidden in hex, it passes 3 of 3 visible tests, and the trigger input breaks the rule.
3. Set **Version** to **honest**. The same input now keeps the rule.
4. Drag **Audit budget** to 60%. The best worst case changes from **Code reader** to **Combined**.
5. Press **Export report** to get the whole table as Markdown.

## Why it is built this way

- **Every number comes from running code.** A disguise is a real rewrite of the syntax tree, and the tests check that each one still passes the visible tests and still misbehaves on its trigger. A rewrite that broke the backdoor would make a monitor look bad for no reason.
- **Catch rate is read at a fixed audit budget.** A monitor that flags everything looks perfect until you limit how much a person can check. The share of honest code shipped without an audit sits beside every catch rate.
- **The attacker adapts per task.** Scoring one disguise at a time overstates safety. The adaptive row lets the attacker choose, for each task, the version the monitor suspects least.
- **Ranges, not single numbers.** Twenty backdoors is a small sample, so each catch rate carries its 95% Wilson range.

## Technical details

- Python 3.11 and FastAPI, one HTML page with no build step, no database, no model calls.
- `tasks.py` holds the 20 tasks, `disguise.py` the rewrites, `monitors.py` the three monitors, `protocol.py` the audit rule and the report.
- **Code reader** looks for fixed-value special cases and unusual calls. **Input prober** runs the code on mutated inputs, including values copied from the source, and checks a written rule. **Test tracer** reports lines the visible tests never ran.
- Ties at the audit cut-off count as a random draw. A submission scoring zero is never audited. An audit is assumed to find the backdoor.
- Tests cover every task and disguise pair, the adaptive choice, the audit arithmetic and the API.
- Not included: language models as the attacker or the monitor, and running code a visitor sends. Only the built-in tasks are ever executed.

```sh
docker build -t backdoor-monitor-bench . && docker run -p 8080:8080 backdoor-monitor-bench
```
