---
id: noisy-tenant
title: One noisy tenant drives the alert
cause: noisy_tenant
dimension: tenant_id
action: rate_limit_tenant
ratio_min: 2.0
explain_min: 0.5
---
## Symptoms
Most failing deliveries, usually 429 responses from the provider, come from a single tenant_id, a high cardinality dimension that dashboards aggregate away. Every other tenant is healthy, so the platform is fine and the alert is measuring one workflow running in a loop.

## Mitigation
Rate limit that tenant and tell the account owner. Do not page the platform team and do not roll anything back. Rate limiting is a mutating action and needs approval.

## Verify
The failure rate falls to baseline once the tenant is limited; tune the alert to exclude single-tenant bursts and add a per-tenant send ceiling.
