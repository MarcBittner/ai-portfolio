# agent-evals

Agent trajectory evaluation. Most agent demos show one good run; this bench scores
**how** an agent got there, and whether it gets there **every time**. It ships 30 tasks
for a small tool-using agent (a minimal ReAct loop over four deterministic tools),
runs it under different configurations, and ranks them on a leaderboard with a
per-task drill-down that diffs each trajectory against the gold path. Offline,
deterministic for a given seed, no keys or paid account required.

## What is scored

| metric | definition |
|---|---|
| task success | a per-task checker on the final answer (numeric within tolerance, or substring) |
| trajectory quality | failed calls, redundant calls (a repeat of an earlier call), extra calls (successful but not on the gold path), loops (3+ identical calls), steps vs gold, and **trajectory F1** (precision = matched/calls, recall = matched/gold steps) |
| cost | estimated tokens (characters / 4, prompt rebuilt each step) and dollars at a $1 / $5 per M-token reference price |
| latency | wall time per run on this machine (varies; everything else is deterministic) |
| consistency | **pass^k**: per task, the chance that k runs all succeed (`C(c,k)/C(n,k)` with c successes in n runs); the leaderboard averages it over tasks |

A call matches a gold step when it is the same tool with the same observation, in any
order, so `0.15*240` and `15/100*240` both match. Failed calls never match.

## Configs compared

planner (`rule`, `llm`) x step budget (`2`, `4`, `8` tool calls) x tool descriptions
(`terse`, `rich`) = 12 configs. Descriptions are part of the prompt, so rich ones cost
more tokens.

- `rule`: deterministic regex intents. It cannot solve every task by design.
- `llm`: with a reachable provider and `use_llm: true`, a real model (capped at 24 live
  runs per request). **Offline it is a seeded stand-in**: it follows the gold path and
  makes random mistakes (wrong tool, bad arguments, repeated or looping calls, a wrong
  final answer), more often with terse descriptions. It models model unreliability, not
  intelligence. Results report `planner_used` so the two are never confused.

## Recorded offline results

k = 5 seeded runs, seed 7, `./run.sh demo` (latency omitted: machine-dependent).

| # | config | pass^k | success | traj F1 | $/run |
|---|---|---|---|---|---|
| 1 | `llm|steps8|rich` | 0.900 | 0.973 | 0.968 | 0.00088 |
| 2 | `llm|steps4|rich` | 0.833 | 0.967 | 0.952 | 0.00089 |
| 3 | `rule|steps2|terse` | 0.800 | 0.800 | 0.817 | 0.00037 |
| 4 | `rule|steps4|terse` | 0.800 | 0.800 | 0.817 | 0.00037 |
| 5 | `rule|steps8|terse` | 0.800 | 0.800 | 0.817 | 0.00037 |
| 6 | `rule|steps2|rich` | 0.800 | 0.800 | 0.817 | 0.00078 |
| 7 | `rule|steps4|rich` | 0.800 | 0.800 | 0.817 | 0.00078 |
| 8 | `rule|steps8|rich` | 0.800 | 0.800 | 0.817 | 0.00078 |
| 9 | `llm|steps8|terse` | 0.667 | 0.927 | 0.925 | 0.00045 |
| 10 | `llm|steps4|terse` | 0.667 | 0.933 | 0.893 | 0.00047 |
| 11 | `llm|steps2|rich` | 0.567 | 0.860 | 0.942 | 0.00080 |
| 12 | `llm|steps2|terse` | 0.367 | 0.760 | 0.856 | 0.00037 |

Reading it:

- pass^k is much harsher than success: `llm|steps4|terse` succeeds on 93% of runs but
  only 67% of tasks pass all 5 runs.
- Rich descriptions cost about 3x the prompt tokens (706 vs 250 per run at `steps8`) and buy reliability
  (`llm|steps8` 0.667 -> 0.900 pass^k).
- A small step budget hurts only when the agent makes a mistake: `rule` is unaffected by
  the budget, `llm|steps2` loses recoveries.
- The rule planner is cheap and repeatable (pass^k equals success) but is capped at
  80%. Unsolved by `rule`:

- `t10` How many ounces are in 2 pounds?
- `t23` How many days between the founding of Quillon Labs and the launch of the Halden project?
- `t25` How much do 8 standard parcels weigh in pounds?
- `t28` Convert 72 fahrenheit to celsius and then to kelvin
- `t29` What is 15% of 240, plus 8?
- `t30` How many days between 2024-02-28 and 2024-03-01, times 3?

## Run it

```
./run.sh setup && ./run.sh demo && ./run.sh test
./run.sh serve        # http://127.0.0.1:8040
./run.sh smoke        # live HTTP smoke/regression suite (or --url <deploy>)
```

Regenerate the recorded findings: `python -m agent_evals.prebake`.

## API

| route | |
|---|---|
| `GET /health`, `GET /providers` | liveness, provider order, limits, reference prices |
| `GET /suite` | tools (both description styles) and the 30 tasks with gold paths and checkers |
| `POST /run` | one config over all or selected tasks, k seeded runs, optional trajectory + gold diff |
| `POST /compare` | many configs (default 12, max 24), leaderboard sorted by `pass_k`, `success_rate`, `traj_f1`, `cost` or `latency` |
| `GET /findings`, `GET /default-configs` | recorded offline results, the default grid |

## Safety

Tools are pure and sandboxed (the calculator walks a whitelisted AST, never `eval`).
Model output is never trusted: unparseable or hostile actions become failed tool calls
and are scored as such. Request sizes, `k`, config count and live-model runs are capped;
errors never echo keys or tracebacks.

## Honest limits

30 tasks over four tools is small and lexically easy; read rankings, not absolutes.
The offline `llm` rows are a stand-in. Token counts are estimates. Real-model results
appear only when a provider is reachable and are capped to a small subset.
