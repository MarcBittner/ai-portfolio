---
id: noisy-tenant
title: One noisy tenant drives the alert
cause: noisy_tenant
dimension: customer_id
action: rate_limit_customer
ratio_min: 2.0
explain_min: 0.5
---
## Symptoms
Most failing requests, often 401 or 429 responses, come from a single customer_id: a credential-stuffing run or a client in a retry loop. Every other customer is healthy, so the edge is fine and the alert is measuring one tenant.

## Mitigation
Apply a WAF rate limit to that customer and tell the account owner. Do not page the platform team and do not change routing. A rate limit is a mutating action and needs approval.

## Verify
Error rate falls to baseline once the customer is limited; tune the alert to exclude single-customer bursts.
