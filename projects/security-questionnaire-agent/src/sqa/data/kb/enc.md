# Encryption Standard
Reviewed: 2026-06-10
Owner: Security Engineering

## At rest [enc.rest]
All customer data is encrypted at rest with AES-256. This covers production databases, object storage, and backups. Disk-level encryption is provided by the cloud provider and is enabled by default on every volume. Laptops that handle company data use full-disk encryption enforced by device management.

## In transit [enc.transit]
Connections to the service require TLS 1.2 or higher. TLS 1.0 and TLS 1.1 were disabled company-wide in 2024 and are not accepted by any public endpoint. Internal service-to-service traffic uses mutual TLS. HTTP requests are redirected to HTTPS and HSTS is enabled.

## Key management [enc.keys]
Encryption keys are stored in a managed key management service and are never kept in source code. Data-encryption keys are rotated every 12 months and root keys are reviewed annually. Access to key administration requires two-person approval and is logged.

## Customer-managed keys [enc.cmk]
Customer-managed keys (bring your own key) are not generally available. The capability is on the roadmap and enterprise customers can join the design partner list through their account manager.
