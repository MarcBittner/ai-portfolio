# Access Control Policy
Reviewed: 2026-04-22
Owner: IT and Security

## Multi-factor authentication [iam.mfa]
Multi-factor authentication is required for all employees on every system that holds company or customer data, including single sign-on, the cloud console, source control and production access. Hardware security keys are required for production administrators. SMS codes are not an accepted second factor.

## Least privilege and access reviews [iam.review]
Access is granted by role and follows least privilege. Managers recertify the access of their team every quarter, and the security team reviews all privileged accounts monthly. Production access is time-limited and requires an approved ticket.

## Offboarding [iam.offboard]
Access for departing employees is removed within 24 hours of their last day, and immediately for involuntary departures. Devices are collected and wiped, and shared credentials they knew are rotated.

## Shared accounts [iam.shared]
Shared or generic accounts are prohibited. Every action in production is attributable to a named person or a registered service identity. Service credentials are stored in the secrets manager and rotated every 90 days.
