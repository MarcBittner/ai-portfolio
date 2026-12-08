# Secure Development Lifecycle
Reviewed: 2026-07-09
Owner: Engineering

## Code review and testing [sdlc.review]
Every change is peer reviewed and must pass automated tests before it is merged. Static analysis and secret scanning run on every pull request, and dependencies are scanned for known vulnerabilities daily.

## Penetration testing [sdlc.pentest]
An independent third party performs a penetration test of the application and infrastructure once a year and after major architectural changes. A summary of the latest report is available to customers under NDA.

## Vulnerability remediation [sdlc.vuln]
Critical vulnerabilities are fixed within 7 days, high within 30 days and medium within 90 days of discovery. Exceptions require written approval from the security lead and an expiry date.
