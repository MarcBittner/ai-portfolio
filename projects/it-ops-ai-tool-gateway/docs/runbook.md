# Runbook: AI tool gateway

## A call was refused
Read the rule in the audit entry. `secret_expired`: rotate the registration's client secret, update the secret store, restart the proxy. `scope_missing`: decide whether the registration should have the scope; the scan lists scopes no tool uses, which is the other direction. `conditional_access`: the requester's device is not compliant; fix the device, not the policy. `legal_hold`: do not override; ask Legal.

## A call is held
Only IT Operations approves, and never the requester. Approval opens a ticket and writes a second audit entry naming the approver.

## Rotation
Secrets expiring within 14 days appear in the registration scan. Rotate before expiry; an expired secret stops every call from that registration before scopes are checked.

## Audit
Verify the chain after any incident. A broken chain names the first edited entry.
