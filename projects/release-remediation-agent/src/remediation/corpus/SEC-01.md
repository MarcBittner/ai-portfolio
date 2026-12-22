---
id: SEC-01
title: Risk exception authority
audience: security-lead
---
## Requirement
Only a security lead may approve a risk exception. An exception for a critical finding expires after at most 30 days and needs a named mitigation.
## Remediation
Record the finding, the mitigation, the owner and the expiry date in the exception register before the release proceeds.
## Verification
The release gate reads the register and blocks expired exceptions.
