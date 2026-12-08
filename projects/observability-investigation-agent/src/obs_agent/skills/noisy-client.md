---
id: noisy-client
title: One noisy customer drives the alert
cause: noisy_client
dimension: customer_id
action: rate_limit_customer
ratio_min: 2.0
explain_min: 0.5
---
## Symptoms
Most failing requests, often 401 or 429 responses, come from a single customer_id, a high cardinality dimension that dashboards aggregate away. Every other customer is healthy, so the platform is fine and the alert is measuring one client.

## Mitigation
Rate limit that customer and tell the account owner. Do not page the platform team and do not roll anything back. Rate limiting is a mutating action and needs approval.

## Verify
Error rate falls to baseline once the customer is limited; tune the alert to exclude single-customer bursts.
