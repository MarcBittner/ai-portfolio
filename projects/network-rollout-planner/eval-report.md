# Eval report

Offline, deterministic, no model call. Faults are injected into generated and validated policies.

## Generated plans

| customer | probes passed | ready | clean diagnosis |
|---|---|---|---|
| freightco | 9/9 | True | True |
| clinicco | 8/8 | True | True |
| ledgerco | 6/6 | True | True |

## Per cause

| cause | tp | fp | fn | precision | recall |
|---|---|---|---|---|---|
| POLICY-UNDEFINED-REF | 3 | 0 | 0 | 1.00 | 1.00 |
| ROUTE-NOT-APPROVED | 4 | 0 | 0 | 1.00 | 1.00 |
| ROUTE-NOT-ADVERTISED | 3 | 0 | 0 | 1.00 | 1.00 |
| ROUTE-OVERLAP | 2 | 0 | 0 | 1.00 | 1.00 |
| ACL-PORT-MISSING | 4 | 0 | 0 | 1.00 | 1.00 |
| ACL-NO-RULE | 3 | 0 | 0 | 1.00 | 1.00 |
| TAG-MISSING | 2 | 0 | 0 | 1.00 | 1.00 |
| OVER-BROAD | 4 | 0 | 0 | 1.00 | 1.00 |

Exact cause set on 22/22 cases; fix re-verified on 22/22.
Regression gate: precision and recall at least 0.9 per cause, every fix verified: PASS.

## Cases

| customer | fault | expected | found | exact | fix verified |
|---|---|---|---|---|---|
| freightco | route_unapproved | ROUTE-NOT-APPROVED | ROUTE-NOT-APPROVED | True | True |
| freightco | route_unadvertised | ROUTE-NOT-ADVERTISED | ROUTE-NOT-ADVERTISED | True | True |
| freightco | port_missing | ACL-PORT-MISSING | ACL-PORT-MISSING | True | True |
| freightco | rule_deleted | ACL-NO-RULE | ACL-NO-RULE | True | True |
| freightco | overbroad | OVER-BROAD | OVER-BROAD | True | True |
| freightco | tag_missing | TAG-MISSING | TAG-MISSING | True | True |
| freightco | undefined_ref | POLICY-UNDEFINED-REF | POLICY-UNDEFINED-REF | True | True |
| clinicco | route_unapproved | ROUTE-NOT-APPROVED | ROUTE-NOT-APPROVED | True | True |
| clinicco | route_unadvertised | ROUTE-NOT-ADVERTISED | ROUTE-NOT-ADVERTISED | True | True |
| clinicco | port_missing | ACL-PORT-MISSING | ACL-PORT-MISSING | True | True |
| clinicco | rule_deleted | ACL-NO-RULE | ACL-NO-RULE | True | True |
| clinicco | overbroad | OVER-BROAD | OVER-BROAD | True | True |
| clinicco | tag_missing | TAG-MISSING | TAG-MISSING | True | True |
| clinicco | undefined_ref | POLICY-UNDEFINED-REF | POLICY-UNDEFINED-REF | True | True |
| ledgerco | route_unapproved | ROUTE-NOT-APPROVED | ROUTE-NOT-APPROVED | True | True |
| ledgerco | route_unadvertised | ROUTE-NOT-ADVERTISED | ROUTE-NOT-ADVERTISED | True | True |
| ledgerco | port_missing | ACL-PORT-MISSING | ACL-PORT-MISSING | True | True |
| ledgerco | rule_deleted | ACL-NO-RULE | ACL-NO-RULE | True | True |
| ledgerco | overbroad | OVER-BROAD | OVER-BROAD | True | True |
| ledgerco | overlap | ROUTE-OVERLAP | ROUTE-OVERLAP | True | True |
| ledgerco | undefined_ref | POLICY-UNDEFINED-REF | POLICY-UNDEFINED-REF | True | True |
| ledgerco | as-found | ACL-PORT-MISSING+OVER-BROAD+ROUTE-NOT-APPROVED+ROUTE-OVERLAP | ACL-PORT-MISSING, OVER-BROAD, ROUTE-NOT-APPROVED, ROUTE-OVERLAP | True | True |
