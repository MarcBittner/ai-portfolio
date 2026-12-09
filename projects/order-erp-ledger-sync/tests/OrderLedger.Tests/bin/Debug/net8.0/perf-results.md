Outbox claim query over 200,000 outbox rows, 40 of them pending (SQL Server 2022)

| | logical reads | avg ms (50 runs) | plan operators |
|---|---:|---:|---|
| no index | 1,622 | 22.58 | Sort > Clustered Index Scan |
| filtered index IX_Outbox_Due | 2 | 0.65 | Top > Nested Loops > Compute Scalar > Constant Scan > Index Seek |
