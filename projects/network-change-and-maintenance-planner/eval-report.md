# Eval report

Offline and deterministic: no model is called. Regenerate with `python -m netchange.evaluate --write`.

Gate: **PASS**

## Incident triage

| cause | cases | correct | no-action rule | evidence resolves |
|---|---|---|---|---|
| optic_degraded | 2 | 2 | 2 | 2 |
| fiber_path | 2 | 2 | 2 | 2 |
| congestion | 2 | 2 | 2 | 2 |
| mtu_mismatch | 2 | 2 | 2 | 2 |
| expected_maintenance | 2 | 2 | 2 | 2 |
| noise | 2 | 2 | 2 | 2 |

## Change requests

| id | change | expected | got | rollback | evidence |
|---|---|---|---|---|---|
| CR-101 | Replace failing 400G transceiver on leaf1 to spine2 | APPROVE | APPROVE | ok | ok |
| CR-102 | Upgrade spine1 EOS during the afternoon | REJECT | REJECT | ok | ok |
| CR-103 | Upgrade spine1 EOS in the quiet window | APPROVE WITH CONDITIONS | APPROVE WITH CONDITIONS | ok | ok |
| CR-104 | Upgrade spine1 and spine2 at the same time | REJECT | REJECT | ok | ok |
| CR-105 | Replace the single-homed HPC leaf5 mid-morning | REJECT | REJECT | ok | ok |
| CR-106 | Replace leaf5 in the HPC quiet window | APPROVE WITH CONDITIONS | APPROVE WITH CONDITIONS | ok | ok |
| CR-107 | Replace leaf4 while its serving pair leaf3 is already busy | REJECT | REJECT | ok | ok |
| CR-108 | Add leaf7 for a new GPU pod | APPROVE WITH CONDITIONS | APPROVE WITH CONDITIONS | ok | ok |
| CR-109 | Add leaf7 and leaf8 in one change | REJECT | REJECT | ok | ok |
| CR-110 | Replace leaf2 of the pretraining pair | APPROVE WITH CONDITIONS | APPROVE WITH CONDITIONS | ok | ok |

## Closed-loop checks

- ok: suggested window for CR-102 turns the reject into an approval
- ok: rolling alternative for CR-104 is accepted step by step
