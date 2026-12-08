---
id: connection-leak
title: One application holding most connections
cause: connection_leak
dimension: app
action: set_connection_limit
---
## Symptoms
Connections approach max_connections on a primary. One application's connection count is several times its baseline and most of its sessions are idle or idle in transaction. Other applications start to see connection errors.

## Mitigation
Cap the offending role's connections and terminate its idle-in-transaction sessions. This is a mutating action: propose it, wait for approval, and record who approved it. Put a pooler in front of the database for batch workloads.

## Verify
Connection use falls below the alert threshold and the other applications stop seeing errors. Ask the owning team to fix the leak and add a per-role limit in Terraform.
