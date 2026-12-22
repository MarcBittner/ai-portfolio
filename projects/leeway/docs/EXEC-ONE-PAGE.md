# How much may the AI decide alone? One page

**Question.** Before building an agent, which kinds of case has it earned the right to approve without a person?

**Tested on** real public decisions: California independent medical reviews. Rules found on 2019 to 2024, tested on 3,268 reviews from 2025 and 2026. These are only disputed denials, written by reviewers who knew the outcome.

**Answer.** No kind has earned it yet. One needs no AI at all. Of 24 kinds of case with enough later volume:

| | Kinds |
|---|---|
| An AI rule earned the right to approve alone | 0 |
| Approve without review: no AI needed | 1: knee lubricant injections. Experts approved 94 of 95 later cases, floor 0.943, so review adds little. This share was known before the target was set |
| Suggest to a person | 3: weight-loss drugs, biologics, diabetes drugs |
| Do not automate | 1: hormones |
| Not enough data | 19 |

**The nearest.** Weight-loss drugs: the rule approved 172 later cases and was right on 168, floor 0.942. Approving every case that records facts is right 96.2 %, so the rule is not yet shown to be better. At the same error rate, about 505 more reviewed cases would settle it.

**The shortcut that fails.** Approving every weight-loss case is right 92 % of the time. Its floor is 0.896, under the 0.90 agreed in advance.

**What would change it.** After every sentence that judges is removed, most recent reviews have under 200 characters of facts left, so most kinds cannot be tested. A client's intake record would fix that.

**It never denies.**

**Next step on your data.** Two weeks: export, agreed target, map, expert questions, shadow run.
