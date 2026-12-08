# Eval report

Offline and deterministic: no model is called. Regenerate with `python -m stratadv.evaluate --write`.

Gate: **PASS**

## Incident diagnosis

| cause | cases | correct | action rule | evidence resolves |
|---|---|---|---|---|
| autoscaler_ceiling | 2 | 2 | 2 | 2 |
| webhook_timeout | 2 | 2 | 2 | 2 |
| oidc_trust | 2 | 2 | 2 | 2 |
| dns_conntrack | 2 | 2 | 2 | 2 |
| pdb_blocks_drain | 2 | 2 | 2 | 2 |
| noisy_neighbour | 2 | 2 | 2 | 2 |
| expected_maintenance | 2 | 2 | 2 | 2 |

## Roadmap invariants

- ok: commitment is never ranked before right-sizing and spot
- ok: finance weights put a cost lever first
- ok: reliability weights put upgrade or SLO first
- ok: security weights put workload identity first
- ok: every wave on a cluster with an exhausted budget is held

## Design-doc citation checker (should reject every corrupted draft and accept the template)

- ok: invented number
- ok: unknown fact id
- ok: no citation
- ok: number from another fact
- ok: empty
- ok: too long
- ok: one uncited sentence
- ok: cites a fact but changes its number
- ok: the deterministic template passes its own checker
