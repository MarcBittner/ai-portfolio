# Eval report

Offline and deterministic: no model is called. Regenerate with `python -m scaledesk.evaluate --write`.

Gate: **PASS**

## Planning invariants

- ok: faster growth never reaches a limit later
- ok: faster growth never leaves fewer limits late
- ok: zero growth never saturates
- ok: a limit with a higher elasticity is reached sooner at equal headroom
- ok: overlapping incident windows are merged, the worse impact counting once
- ok: uptime is never above 100 and a breached service is below its target
- ok: vendor levers never exceed the projected bill
- ok: levers always improve gross margin
- ok: more growth never lowers six-month demand
- ok: a database-heavy surge plan triggers a database administrator hire
- ok: every incident has its own facts and a template that passes the checker
- ok: every vendor brief template passes the checker
- ok: the plan template passes the checker in every scenario
- ok: the downtime sum is order-independent

## Citation checker (rejects every corrupted draft, accepts the template)

- ok: invented number
- ok: unknown fact id
- ok: no citation
- ok: number from another fact
- ok: empty
- ok: too long
- ok: one uncited sentence
- ok: cites a fact but changes its number
- ok: the deterministic template passes its own checker
