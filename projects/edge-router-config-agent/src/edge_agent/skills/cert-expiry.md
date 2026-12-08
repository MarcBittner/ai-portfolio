---
id: cert-expiry
title: Expired TLS certificate on part of the fleet
cause: cert_expiry
dimension: cert_id
action: renew_cert
ratio_min: 2.5
explain_min: 0.5
cert_warn_days: 14
---
## Symptoms
Requests fail with 525 handshake errors only when served with one cert_id, because a renewal did not reach every POP. Durations are short: the connection never gets past the TLS handshake. Alert on certificate expiry at 14 days so this is found before customers are.

## Mitigation
Reissue the certificate and deploy it to the POPs that still serve the old cert_id. Pushing a certificate is a mutating action and needs approval.

## Verify
All POPs report the same cert_id and 525 responses stop. Add the missing POPs to the renewal job's target list.
