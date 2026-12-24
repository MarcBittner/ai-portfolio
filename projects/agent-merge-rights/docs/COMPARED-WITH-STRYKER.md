# Compared with Stryker

Stryker 10.2.0 with its Vitest runner ran once on `sample/` on 2026-12-24. Its report is stored in `docs/stryker-report.json`. `npm run compare` runs it again and writes this file. A test compares a new run of the built-in engine with the stored report.

**379 of 379 changes that both tools make have the same result: 100.0 %.**

| Kind | Compared | Same result |
| --- | ---: | ---: |
| arithmetic | 95 | 95 |
| boolean | 62 | 62 |
| boundary | 64 | 64 |
| comparison | 112 | 112 |
| early return | 1 | 1 |
| state name | 45 | 45 |

## Differences

None.

## What is not compared

- 278 changes only the built-in engine makes. Stryker does not change numeric constants and does not remove single calls. The wrong timeouts of this demo are therefore not in a Stryker report: Stryker shows the same gap through `>=` that becomes `>`.
- 175 changes only Stryker makes, mostly empty texts and empty blocks of functions that return something.
- Two kinds are paired by place, not by text. For a state name the built-in engine takes another state, Stryker an empty text. For an early return Stryker empties the function.
- Kinds of Stryker that have no counterpart were switched off for this run: arrays, objects, arrow functions, whole conditions, method names, optional chaining, regular expressions, signs.
