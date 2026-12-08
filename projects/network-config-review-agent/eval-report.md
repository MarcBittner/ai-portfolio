# Eval report (offline, deterministic)

10 seeded node snapshots, each with a stored answer key. Two have no problem (`clean-baseline`, `noisy-alert`) and must produce no action.

| rule | tp | fp | fn | precision | recall | f1 |
|---|---|---|---|---|---|---|
| NET-SHADOW-001 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| NET-ISO-001 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| NET-DNS-001 | 2 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| NET-FLOW-001 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| NET-ROUTE-001 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| NET-SNAT-001 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| NET-CT-001 | 2 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| **all** | 9 | 0 | 0 | 1.0 | 1.0 | 1.0 |

| scenario | expected root causes | found | match |
|---|---|---|---|
| dns-egress | NET-DNS-001 dns:10.244.0.53 | NET-DNS-001 dns:10.244.0.53 | yes |
| tenant-shadow | NET-SHADOW-001 rule:temp: debug cross-namespace | NET-SHADOW-001 rule:temp: debug cross-namespace | yes |
| clean-baseline | none | none | yes |
| conntrack-full | NET-CT-001 sysctl:nf_conntrack_max | NET-CT-001 sysctl:nf_conntrack_max | yes |
| missing-snat | NET-SNAT-001 rule:masquerade pod egress | NET-SNAT-001 rule:masquerade pod egress | yes |
| stale-route | NET-ROUTE-001 route:blackhole 10.244.1.0/24 | NET-ROUTE-001 route:blackhole 10.244.1.0/24 | yes |
| noisy-alert | none | none | yes |
| mixed-small-node | NET-CT-001 sysctl:nf_conntrack_max; NET-DNS-001 dns:10.244.0.53 | NET-CT-001 sysctl:nf_conntrack_max; NET-DNS-001 dns:10.244.0.53 | yes |
| exposed-database | NET-ISO-001 intent:db-not-exposed | NET-ISO-001 intent:db-not-exposed | yes |
| ingress-closed | NET-FLOW-001 intent:ingress-https | NET-FLOW-001 intent:ingress-https | yes |

| metric | value | floor |
|---|---|---|
| f1 | 1.0 | 1.0 |
| fix_verified | 1.0 | 1.0 |
| gating | 1.0 | 1.0 |
| no_action | 1.0 | 1.0 |
| evidence | 1.0 | 1.0 |

Gate: **PASS**
