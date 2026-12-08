# Eval report

Offline and deterministic: no model is called. Regenerate with `python -m sizer.evaluate --write`.

Gate: **PASS**

## Requirement extraction (10/10)

| note | expected | got |
|---|---|---|
| Auditors want 802.1X on every port by Q3. | dot1x | dot1x |
| The printers cannot do 802.1X. | dot1x, mab | dot1x, mab |
| Visitors use one shared password. | guest | guest |
| We bought 60 desk phones last year. | voice | voice |
| Pickers roam with handhelds all day. | roaming | roaming |
| We run two internet circuits, one per carrier. | dual_wan | dual_wan |
| Can we pay by subscription, one bill? | subscription | subscription |
| The lobby has a nice view of the lake. | - | - |
| Lunch is at noon on Fridays. | - | - |
| 36 PoE cameras cover the dock. | cameras | cameras |

## Clean designs

| customer | expected failures | got |
|---|---|---|
| cedar-point | none | none |
| mesa-verde | none | none |
| bluff-street | addressing | addressing |

## Validators on planted defects (23/23)

| check | planted | detected | false alarms |
|---|---|---|---|
| ports | 3 | 3 | 0 |
| poe | 3 | 3 | 0 |
| aps | 3 | 3 | 0 |
| uplinks | 3 | 3 | 0 |
| vni | 6 | 6 | 0 |
| addressing | 3 | 3 | 0 |
| dot1x | 2 | 2 | 0 |

## Sizing against hand calculation

| floor | expected APs | got |
|---|---|---|
| hq-1 | 5 | 5 |
| hq-2 | 8 | 8 |
| hq-3 | 5 | 5 |
| dc-w | 9 | 9 |
| dc-c | 2 | 2 |
| lake-1 | 6 | 6 |
| river-1 | 5 | 5 |

- ok: applying the renumber fix turns the blocked clinic design ready
