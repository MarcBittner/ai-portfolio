# Eval report

19 labelled scenarios: cause exact match 100%, ready/blocked 100%. 7 patch cases: 100%. Gate (status and patch 100%, cause >= 90%): PASS.

| scenario | expected causes | got | status |
|---|---|---|---|
| healthy install | - | - | ready ok |
| failed upgrade as recorded | image_pull_unauthorized, probe_port_mismatch, storage_class_missing | image_pull_unauthorized, probe_port_mismatch, storage_class_missing | ready ok |
| old cluster as recorded | cluster_incompatible, ingress_tls_missing, memory_limit_too_low | cluster_incompatible, ingress_tls_missing, memory_limit_too_low | blocked ok |
| rotated registry secret | image_pull_unauthorized | image_pull_unauthorized | ready ok |
| renamed storage class | storage_class_missing | storage_class_missing | ready ok |
| probe on the wrong port | probe_port_mismatch | probe_port_mismatch | ready ok |
| memory limit too low | memory_limit_too_low | memory_limit_too_low | ready ok |
| certificate missing, none to use | ingress_tls_missing | ingress_tls_missing | blocked ok |
| certificate renamed | ingress_tls_missing | ingress_tls_missing | ready ok |
| ingress class not installed | ingress_class_missing | ingress_class_missing | ready ok |
| requests fit no node | unschedulable_requests | unschedulable_requests | ready ok |
| egress to auth blocked | egress_blocked | egress_blocked | ready ok |
| rbac switched off | rbac_missing | rbac_missing | ready ok |
| autoscaler on an old cluster | cluster_incompatible | cluster_incompatible | ready ok |
| misspelled values key | values_key_typo | values_key_typo | ready ok |
| fault with no log yet | egress_blocked | egress_blocked | ready ok |
| log claims OOM, limit is fine | memory_limit_too_low | memory_limit_too_low | blocked ok |
| two faults | image_pull_unauthorized, memory_limit_too_low | image_pull_unauthorized, memory_limit_too_low | ready ok |
| three faults | egress_blocked, rbac_missing, storage_class_missing | egress_blocked, rbac_missing, storage_class_missing | ready ok |

| patch case | expected | got | causes found |
|---|---|---|---|
| harborline: values unchanged | ready (-) | ready ok | - |
| harborline: readiness port 9999 | blocked (probe_port_mismatch) | blocked ok | probe_port_mismatch |
| fenwick: customer's own attempt | blocked (image_pull_unauthorized) | blocked ok | image_pull_unauthorized, probe_port_mismatch, storage_class_missing, values_key_typo |
| orrin: customer's own attempt | blocked (cluster_incompatible) | blocked ok | cluster_incompatible, ingress_tls_missing, memory_limit_too_low |
| harborline: bigger memory limit | ready (-) | ready ok | - |
| harborline: broken yaml | blocked (-) | blocked ok | - |
| harborline: bad quantity | blocked (-) | blocked ok | - |

| cause | tp | fp | fn | precision | recall |
|---|---|---|---|---|---|
| cluster_incompatible | 2 | 0 | 0 | 1.00 | 1.00 |
| egress_blocked | 3 | 0 | 0 | 1.00 | 1.00 |
| image_pull_unauthorized | 3 | 0 | 0 | 1.00 | 1.00 |
| ingress_class_missing | 1 | 0 | 0 | 1.00 | 1.00 |
| ingress_tls_missing | 3 | 0 | 0 | 1.00 | 1.00 |
| memory_limit_too_low | 4 | 0 | 0 | 1.00 | 1.00 |
| probe_port_mismatch | 2 | 0 | 0 | 1.00 | 1.00 |
| rbac_missing | 2 | 0 | 0 | 1.00 | 1.00 |
| storage_class_missing | 3 | 0 | 0 | 1.00 | 1.00 |
| unschedulable_requests | 1 | 0 | 0 | 1.00 | 1.00 |
| values_key_typo | 1 | 0 | 0 | 1.00 | 1.00 |
