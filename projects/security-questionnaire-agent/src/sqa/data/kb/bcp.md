# Business Continuity and Disaster Recovery
Reviewed: 2026-05-18
Owner: Infrastructure

## Recovery objectives [bcp.rto]
The recovery time objective (RTO) for the production service is 4 hours and the recovery point objective (RPO) is 1 hour. The service runs across three availability zones in one region, with a warm standby in a second region.

## Backups [bcp.backup]
Databases are backed up continuously and snapshots are taken daily. Backups are encrypted and stored in a separate account. A restore test is performed every 6 months.

## Disaster recovery testing [bcp.test]
The disaster recovery plan is documented and a full failover exercise is run once a year. Results and follow-up actions are recorded and reviewed by the engineering leadership team.
