# Failover runbook: orders-api, on-prem to AWS

Declare a failover only when probes from outside the site fail. An internal probe alone is a monitoring fault.

1. Freeze deploys.
2. Check replica lag against the 60 s data-loss limit (RPO). Over the limit: stop and escalate to the service owner.
3. Vault in the DR region: unsealed, service secret present.
4. `ansible-playbook failover.yml --tags converge -e image=IMAGE` to remove drift.
5. `ansible-playbook failover.yml --tags promote -e replica_lag_seconds=N -e rpo_limit_seconds=60 -e standby_dsn=DSN`
6. Deploy, smoke test, then move traffic.

Failback is a planned change, not part of this runbook.
